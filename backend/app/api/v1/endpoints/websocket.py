"""WebSocket endpoints for real-time communication."""

import json
import asyncio
import logging
from typing import Dict, Set
from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Depends, Query
from sqlalchemy.orm import Session
from jose import JWTError, jwt

from app.api.deps import get_db
from app.core.config import settings
from app.api.v1.endpoints.auth import get_user_by_email, SECRET_KEY, ALGORITHM
from app.models.run import Run
from app.models.insight import Insight

logger = logging.getLogger(__name__)
router = APIRouter()


class ConnectionManager:
    """Manages WebSocket connections."""
    
    def __init__(self):
        # Active connections mapped by client ID
        self.active_connections: Dict[str, WebSocket] = {}
        # Track subscriptions (run_id -> set of client_ids)
        self.subscriptions: Dict[str, Set[str]] = {}
    
    async def connect(self, websocket: WebSocket, client_id: str):
        """Accept and register a new connection."""
        await websocket.accept()
        self.active_connections[client_id] = websocket
        logger.info(f"Client {client_id} connected")
    
    def disconnect(self, client_id: str):
        """Remove a connection."""
        if client_id in self.active_connections:
            del self.active_connections[client_id]
            # Remove from all subscriptions
            for run_id in list(self.subscriptions.keys()):
                if client_id in self.subscriptions[run_id]:
                    self.subscriptions[run_id].remove(client_id)
                    if not self.subscriptions[run_id]:
                        del self.subscriptions[run_id]
            logger.info(f"Client {client_id} disconnected")
    
    def subscribe(self, client_id: str, run_id: str):
        """Subscribe a client to run updates."""
        if run_id not in self.subscriptions:
            self.subscriptions[run_id] = set()
        self.subscriptions[run_id].add(client_id)
        logger.info(f"Client {client_id} subscribed to run {run_id}")
    
    def unsubscribe(self, client_id: str, run_id: str):
        """Unsubscribe a client from run updates."""
        if run_id in self.subscriptions and client_id in self.subscriptions[run_id]:
            self.subscriptions[run_id].remove(client_id)
            if not self.subscriptions[run_id]:
                del self.subscriptions[run_id]
            logger.info(f"Client {client_id} unsubscribed from run {run_id}")
    
    async def send_personal_message(self, message: str, client_id: str):
        """Send a message to a specific client."""
        if client_id in self.active_connections:
            websocket = self.active_connections[client_id]
            await websocket.send_text(message)
    
    async def broadcast_to_run(self, message: str, run_id: str):
        """Broadcast a message to all clients subscribed to a run."""
        if run_id in self.subscriptions:
            for client_id in self.subscriptions[run_id]:
                if client_id in self.active_connections:
                    await self.send_personal_message(message, client_id)
    
    async def broadcast(self, message: str):
        """Broadcast a message to all connected clients."""
        for client_id, connection in self.active_connections.items():
            await connection.send_text(message)


# Global connection manager
manager = ConnectionManager()


async def authenticate_websocket(token: str, db: Session) -> str:
    """Authenticate WebSocket connection using JWT token."""
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        email: str = payload.get("sub")
        if email is None:
            return None
        
        user = get_user_by_email(db, email)
        if user and user.is_active:
            return str(user.id)
    except JWTError:
        return None
    return None


@router.websocket("/ws")
async def websocket_endpoint(
    websocket: WebSocket,
    token: str = Query(..., description="JWT authentication token"),
    db: Session = Depends(get_db)
):
    """
    WebSocket endpoint for real-time updates.
    
    Protocol:
    - Client connects with JWT token
    - Client can subscribe to run updates
    - Server sends real-time updates for subscribed runs
    
    Message format:
    {
        "type": "subscribe|unsubscribe|ping|update|error",
        "run_id": "uuid",  // for subscribe/unsubscribe
        "data": {}  // for updates
    }
    """
    # Authenticate
    client_id = await authenticate_websocket(token, db)
    if not client_id:
        await websocket.close(code=1008, reason="Authentication failed")
        return
    
    await manager.connect(websocket, client_id)
    
    try:
        # Send welcome message
        await websocket.send_text(json.dumps({
            "type": "connected",
            "client_id": client_id,
            "timestamp": datetime.utcnow().isoformat()
        }))
        
        while True:
            # Receive and process messages
            data = await websocket.receive_text()
            
            try:
                message = json.loads(data)
                msg_type = message.get("type")
                
                if msg_type == "ping":
                    # Respond to ping
                    await websocket.send_text(json.dumps({
                        "type": "pong",
                        "timestamp": datetime.utcnow().isoformat()
                    }))
                
                elif msg_type == "subscribe":
                    # Subscribe to run updates
                    run_id = message.get("run_id")
                    if run_id:
                        manager.subscribe(client_id, run_id)
                        await websocket.send_text(json.dumps({
                            "type": "subscribed",
                            "run_id": run_id,
                            "timestamp": datetime.utcnow().isoformat()
                        }))
                
                elif msg_type == "unsubscribe":
                    # Unsubscribe from run updates
                    run_id = message.get("run_id")
                    if run_id:
                        manager.unsubscribe(client_id, run_id)
                        await websocket.send_text(json.dumps({
                            "type": "unsubscribed",
                            "run_id": run_id,
                            "timestamp": datetime.utcnow().isoformat()
                        }))
                
                else:
                    # Unknown message type
                    await websocket.send_text(json.dumps({
                        "type": "error",
                        "message": f"Unknown message type: {msg_type}",
                        "timestamp": datetime.utcnow().isoformat()
                    }))
            
            except json.JSONDecodeError:
                await websocket.send_text(json.dumps({
                    "type": "error",
                    "message": "Invalid JSON",
                    "timestamp": datetime.utcnow().isoformat()
                }))
            except Exception as e:
                logger.error(f"Error processing message: {e}")
                await websocket.send_text(json.dumps({
                    "type": "error",
                    "message": str(e),
                    "timestamp": datetime.utcnow().isoformat()
                }))
    
    except WebSocketDisconnect:
        manager.disconnect(client_id)
    except Exception as e:
        logger.error(f"WebSocket error: {e}")
        manager.disconnect(client_id)


async def send_run_update(run_id: str, update_type: str, data: dict):
    """
    Send update to all clients subscribed to a run.
    
    This should be called from other parts of the application
    when run status changes.
    """
    message = json.dumps({
        "type": "run_update",
        "run_id": run_id,
        "update_type": update_type,
        "data": data,
        "timestamp": datetime.utcnow().isoformat()
    })
    await manager.broadcast_to_run(message, run_id)


async def send_insight_created(run_id: str, insight: Insight):
    """
    Send notification when a new insight is created.
    
    This should be called from the insight creation endpoint.
    """
    message = json.dumps({
        "type": "insight_created",
        "run_id": run_id,
        "insight": {
            "id": str(insight.id),
            "title": insight.title,
            "category": insight.category,
            "priority": insight.priority,
            "confidence_score": insight.confidence_score
        },
        "timestamp": datetime.utcnow().isoformat()
    })
    await manager.broadcast_to_run(message, run_id)


async def send_run_progress(run_id: str, progress: int, message: str):
    """
    Send progress update for a run.
    
    Args:
        run_id: The run ID
        progress: Progress percentage (0-100)
        message: Status message
    """
    update = json.dumps({
        "type": "progress",
        "run_id": run_id,
        "progress": progress,
        "message": message,
        "timestamp": datetime.utcnow().isoformat()
    })
    await manager.broadcast_to_run(update, run_id)