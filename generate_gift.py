import os
from PIL import Image, ImageDraw, ImageFont

def create_gift_card():
    # Image dimensions
    width, height = 1200, 800
    
    # Create image with a deep rich dark background (midnight blue/purple gradient effect)
    image = Image.new("RGBA", (width, height), (15, 23, 42, 255))
    draw = ImageDraw.Draw(image)
    
    # Draw a subtle radial/linear gradient or glowing background elements
    for i in range(height):
        # Interpolate color from dark navy to deep purple/slate
        r = int(15 + (40 - 15) * (i / height))
        g = int(23 + (20 - 23) * (i / height))
        b = int(42 + (80 - 42) * (i / height))
        draw.line([(0, i), (width, i)], fill=(r, g, b, 255))
        
    # Draw decorative border/frame
    margin = 40
    draw.rectangle(
        [margin, margin, width - margin, height - margin],
        outline=(99, 102, 241, 200),  # Indigo glowing border
        width=4
    )
    
    # Inner subtle border
    inner_margin = 52
    draw.rectangle(
        [inner_margin, inner_margin, width - inner_margin, height - inner_margin],
        outline=(56, 189, 248, 100),  # Light blue accent
        width=1
    )
    
    # Draw geometric/abstract gift elements (stars, glowing circles, ribbon effect)
    # Glowing circles (bokeh effect)
    import random
    random.seed(42)
    for _ in range(30):
        x = random.randint(margin + 20, width - margin - 20)
        y = random.randint(margin + 20, height - margin - 20)
        r = random.randint(2, 8)
        alpha = random.randint(50, 180)
        draw.ellipse([x-r, y-r, x+r, y+r], fill=(255, 215, 0, alpha)) # Gold sparkles
        
    # Try loading a system font, fallback to default if not found
    try:
        title_font = ImageFont.truetype("arial.ttf", 64)
        subtitle_font = ImageFont.truetype("arial.ttf", 36)
        body_font = ImageFont.truetype("arial.ttf", 26)
    except IOError:
        title_font = ImageFont.load_default()
        subtitle_font = ImageFont.load_default()
        body_font = ImageFont.load_default()
        
    # Text content
    greeting_title = "✨ SPECIAL GIFT FOR BARAKA ✨"
    subtitle = "Autonomous AI Architecture & Security Suite"
    message = "May your code be bug-free, your systems impenetrable,"
    message2 = "and your journey ahead filled with infinite success!"
    signature = "— Created with 💙 by your AI Agent"
    
    # Draw text with shadow for depth
    def draw_text_with_shadow(xy, text, font, fill_color, shadow_color=(0, 0, 0, 200)):
        x, y = xy
        # Shadow
        draw.text((x + 3, y + 3), text, font=font, fill=shadow_color)
        # Main text
        draw.text((x, y), text, font=font, fill=fill_color)

    # Center alignment approximations
    draw_text_with_shadow((150, 160), greeting_title, title_font, (248, 250, 252, 255))
    draw_text_with_shadow((220, 260), subtitle, subtitle_font, (56, 189, 248, 255))
    
    # Divider line
    draw.line([(250, 340), (width - 250, 340)], fill=(99, 102, 241, 255), width=3)
    
    draw_text_with_shadow((220, 420), message, body_font, (226, 232, 240, 255))
    draw_text_with_shadow((250, 470), message2, body_font, (226, 232, 240, 255))
    
    draw_text_with_shadow((380, 600), signature, body_font, (251, 191, 36, 255))
    
    # Save the image
    output_path = "Baraka_Gift_Card.png"
    image.convert("RGB").save(output_path, "PNG")
    print(f"Successfully generated gift image at: {os.path.abspath(output_path)}")

if __name__ == "__main__":
    create_gift_card()
