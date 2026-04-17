import os
from PIL import Image, ImageDraw, ImageFont

def create_placeholder_image(output_path, text, bg_color, text_color):
    # Create a 800x600 image
    img = Image.new('RGB', (800, 600), color=bg_color)
    d = ImageDraw.Draw(img)
    
    # Try to use a default font
    try:
        font = ImageFont.truetype("arial.ttf", 40)
    except IOError:
        font = ImageFont.load_default()
        
    # Draw text centered
    # Approximate text length for basic centering
    text_length = d.textlength(text, font=font) if hasattr(d, 'textlength') else len(text)*20
    d.text(((800 - text_length) / 2, 280), text, fill=text_color, font=font)
    
    img.save(output_path)

if __name__ == '__main__':
    from certificate_engine.templates import TEMPLATES
    
    os.makedirs('static/previews', exist_ok=True)
    os.makedirs('static/images', exist_ok=True)
    
    for tpl_id, tpl in TEMPLATES.items():
        bg = tuple(int(c * 255) for c in tpl['bg_color'])
        create_placeholder_image(f'static/previews/{tpl_id}.png', tpl['name'], bg, (255, 255, 255))
        
    # Generate logo placeholder
    create_placeholder_image('static/images/logo.png', 'GenC Logo', (37, 99, 235), (255, 255, 255))
    print("Previews and logo generated.")
