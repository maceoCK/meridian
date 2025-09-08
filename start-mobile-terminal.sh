#!/bin/bash

# Start ttyd web terminal server
# This allows you to access your terminal from any device on your network

PORT=7681
INTERFACE="0.0.0.0"  # Listen on all interfaces

# Get local IP address for easy access
LOCAL_IP=$(ipconfig getifaddr en0 || ipconfig getifaddr en1 || echo "localhost")

echo "Starting web terminal server..."
echo "================================"
echo ""
echo "Access from your phone/browser:"
echo "  Local:    http://localhost:$PORT"
echo "  Network:  http://$LOCAL_IP:$PORT"
echo ""
echo "Press Ctrl+C to stop the server"
echo "================================"

# Start ttyd with bash
# Options:
# -p: port number
# -i: interface to bind to
# -c: credentials (username:password) - uncomment to add authentication
ttyd -p $PORT -i $INTERFACE bash

# Optional: Add authentication (uncomment and set your own credentials)
# ttyd -p $PORT -i $INTERFACE -c user:password bash

# Optional: Start with specific working directory
# ttyd -p $PORT -i $INTERFACE -w /Users/maceo.kwik/git/meridian bash