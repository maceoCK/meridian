#!/bin/bash

# Secure Remote Terminal Access Script
# Provides authenticated terminal access from anywhere using ttyd + ngrok

# Configuration
PORT=7681
USERNAME="admin"
PASSWORD="meridian2024"  # Change this to your preferred password
NGROK_DOMAIN=""  # Optional: Set your custom ngrok domain if you have one

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

echo -e "${GREEN}==================================${NC}"
echo -e "${GREEN}Secure Remote Terminal Setup${NC}"
echo -e "${GREEN}==================================${NC}"
echo ""

# Kill any existing ttyd instances
if pgrep ttyd > /dev/null; then
    echo -e "${YELLOW}Stopping existing ttyd instances...${NC}"
    killall ttyd 2>/dev/null
    sleep 2
fi

# Start ttyd with authentication
echo -e "${GREEN}Starting authenticated terminal server...${NC}"
echo -e "  Username: ${YELLOW}$USERNAME${NC}"
echo -e "  Password: ${YELLOW}$PASSWORD${NC}"
echo ""

# Start ttyd in background with authentication
ttyd -p $PORT -i 127.0.0.1 -c "$USERNAME:$PASSWORD" -W bash &
TTYD_PID=$!

# Wait for ttyd to start
sleep 2

# Check if ttyd started successfully
if ! ps -p $TTYD_PID > /dev/null; then
    echo -e "${RED}Failed to start ttyd${NC}"
    exit 1
fi

echo -e "${GREEN}✓ Terminal server started (PID: $TTYD_PID)${NC}"
echo ""

# Start ngrok tunnel
echo -e "${GREEN}Starting ngrok tunnel...${NC}"
echo ""

# Check if user has ngrok account configured
if ! ngrok config check 2>/dev/null | grep -q "Valid"; then
    echo -e "${YELLOW}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
    echo -e "${YELLOW}First-time ngrok setup required!${NC}"
    echo -e "${YELLOW}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
    echo ""
    echo "1. Sign up for free at: https://dashboard.ngrok.com/signup"
    echo "2. Get your auth token from: https://dashboard.ngrok.com/get-started/your-authtoken"
    echo "3. Run: ngrok config add-authtoken YOUR_TOKEN_HERE"
    echo ""
    echo "Then run this script again."
    echo ""
    kill $TTYD_PID 2>/dev/null
    exit 1
fi

# Start ngrok (will show the public URL)
if [ -n "$NGROK_DOMAIN" ]; then
    # Use custom domain if configured
    ngrok http $PORT --domain=$NGROK_DOMAIN
else
    # Use random ngrok subdomain
    echo -e "${GREEN}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
    echo -e "${GREEN}Your terminal is now accessible from anywhere!${NC}"
    echo -e "${GREEN}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
    echo ""
    echo -e "${YELLOW}Look for the 'Forwarding' URL in the ngrok output below${NC}"
    echo -e "${YELLOW}It will look like: https://xxxxx.ngrok.io${NC}"
    echo ""
    echo -e "Login credentials:"
    echo -e "  Username: ${GREEN}$USERNAME${NC}"
    echo -e "  Password: ${GREEN}$PASSWORD${NC}"
    echo ""
    echo -e "${YELLOW}Press Ctrl+C to stop the tunnel${NC}"
    echo -e "${GREEN}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
    echo ""
    
    ngrok http $PORT --log=stdout --log-level=info
fi

# Cleanup on exit
trap "echo -e '\n${YELLOW}Shutting down...${NC}'; kill $TTYD_PID 2>/dev/null; exit" INT TERM

# Wait for ngrok to be terminated
wait