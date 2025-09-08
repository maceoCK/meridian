#!/bin/bash

# Setup script for remote terminal access

echo "======================================"
echo "Remote Terminal Access Setup"
echo "======================================"
echo ""
echo "This will set up secure remote access to your terminal from anywhere."
echo ""

# Check if ngrok is configured
if ! ngrok config check 2>/dev/null | grep -q "Valid"; then
    echo "📱 NGROK SETUP REQUIRED"
    echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
    echo ""
    echo "ngrok provides the secure tunnel to access your terminal from anywhere."
    echo ""
    echo "Steps:"
    echo "1. Open this link to sign up (free): https://dashboard.ngrok.com/signup"
    echo "2. After signing in, get your auth token from:"
    echo "   https://dashboard.ngrok.com/get-started/your-authtoken"
    echo ""
    read -p "Paste your ngrok auth token here: " AUTH_TOKEN
    
    if [ -z "$AUTH_TOKEN" ]; then
        echo "No token provided. Exiting."
        exit 1
    fi
    
    echo ""
    echo "Configuring ngrok..."
    ngrok config add-authtoken "$AUTH_TOKEN"
    
    if [ $? -eq 0 ]; then
        echo "✅ ngrok configured successfully!"
    else
        echo "❌ Failed to configure ngrok"
        exit 1
    fi
else
    echo "✅ ngrok is already configured"
fi

echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "AUTHENTICATION SETUP"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo ""
echo "Set credentials for terminal access:"
echo ""

# Get username
read -p "Enter username (default: admin): " USERNAME
USERNAME=${USERNAME:-admin}

# Get password
while true; do
    read -s -p "Enter password: " PASSWORD
    echo
    read -s -p "Confirm password: " PASSWORD_CONFIRM
    echo
    
    if [ "$PASSWORD" = "$PASSWORD_CONFIRM" ]; then
        break
    else
        echo "Passwords don't match. Try again."
    fi
done

# Update the secure-remote-terminal.sh script with new credentials
cat > secure-remote-terminal.sh << 'EOF'
#!/bin/bash

# Secure Remote Terminal Access Script
# Auto-generated configuration

PORT=7681
USERNAME="REPLACE_USERNAME"
PASSWORD="REPLACE_PASSWORD"

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

clear
echo -e "${BLUE}╔════════════════════════════════════════╗${NC}"
echo -e "${BLUE}║     Secure Remote Terminal Access      ║${NC}"
echo -e "${BLUE}╚════════════════════════════════════════╝${NC}"
echo ""

# Kill existing instances
if pgrep ttyd > /dev/null; then
    echo -e "${YELLOW}⏹  Stopping existing instances...${NC}"
    killall ttyd 2>/dev/null
    sleep 2
fi

# Start ttyd
echo -e "${GREEN}▶  Starting secure terminal server...${NC}"
ttyd -p $PORT -i 127.0.0.1 -c "$USERNAME:$PASSWORD" -W bash &
TTYD_PID=$!

sleep 2

if ! ps -p $TTYD_PID > /dev/null; then
    echo -e "${RED}✗ Failed to start terminal server${NC}"
    exit 1
fi

echo -e "${GREEN}✓ Terminal server running (PID: $TTYD_PID)${NC}"
echo ""

# Start ngrok
echo -e "${BLUE}🌐 Establishing secure tunnel...${NC}"
echo ""
echo -e "${GREEN}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
echo -e "${GREEN}         ACCESS YOUR TERMINAL            ${NC}"
echo -e "${GREEN}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
echo ""
echo -e "📱 On your phone/remote device:"
echo -e "   1. Look for the ${YELLOW}Forwarding URL${NC} below"
echo -e "   2. Open it in your browser"
echo -e "   3. Login with:"
echo -e "      Username: ${GREEN}$USERNAME${NC}"
echo -e "      Password: ${GREEN}[hidden]${NC}"
echo ""
echo -e "${YELLOW}⚠  Keep this terminal open while using${NC}"
echo -e "${RED}⏹  Press Ctrl+C to stop${NC}"
echo -e "${GREEN}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
echo ""

# Cleanup on exit
trap "echo -e '\n${YELLOW}Shutting down...${NC}'; kill $TTYD_PID 2>/dev/null; exit" INT TERM

# Start ngrok
ngrok http $PORT --log=stdout --log-level=info

wait
EOF

# Replace credentials in the script
sed -i '' "s/REPLACE_USERNAME/$USERNAME/g" secure-remote-terminal.sh
sed -i '' "s/REPLACE_PASSWORD/$PASSWORD/g" secure-remote-terminal.sh

chmod +x secure-remote-terminal.sh

echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "✅ SETUP COMPLETE!"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo ""
echo "Your credentials:"
echo "  Username: $USERNAME"
echo "  Password: [saved securely]"
echo ""
echo "To start the remote terminal, run:"
echo "  ./secure-remote-terminal.sh"
echo ""
echo "Would you like to start it now? (y/n)"
read -n 1 -r
echo

if [[ $REPLY =~ ^[Yy]$ ]]; then
    ./secure-remote-terminal.sh
fi