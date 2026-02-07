#!/bin/bash
# Create a simple icon for the application

# Check if ImageMagick is available
if command -v convert &> /dev/null; then
    convert -size 256x256 xc:'#5E81AC' \
        -font DejaVu-Sans-Bold -pointsize 100 \
        -fill white -gravity center \
        -annotate +0+0 'ON' \
        omarchy-notes.png
    echo "Icon created: omarchy-notes.png"
else
    # Create a simple placeholder
    echo "ImageMagick not found. Please install it or provide a custom icon."
    # Create a 1x1 transparent PNG as placeholder
    printf '\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15\xc4\x89\x00\x00\x00\nIDATx\x9cc\x00\x01\x00\x00\x05\x00\x01\r\n-\xb4\x00\x00\x00\x00IEND\xaeB`\x82' > omarchy-notes.png
    echo "Placeholder icon created. Consider adding a custom icon later."
fi
