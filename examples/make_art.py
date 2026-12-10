"""Draw the original, people-free artwork for the portfolio sample."""
from pathlib import Path
from PIL import Image, ImageDraw

art = Image.new("RGB", (1000, 800), "#efcfa2")
draw = ImageDraw.Draw(art)
draw.ellipse((660, 124, 827, 291), fill="#cb755f")
draw.polygon([(0, 480), (114, 380), (240, 375), (364, 440), (485, 365), (635, 337), (816, 412), (1000, 320), (1000, 800), (0, 800)], fill="#a7ae7d")
draw.polygon([(0, 563), (132, 529), (306, 590), (507, 619), (697, 496), (879, 525), (1000, 588), (1000, 800), (0, 800)], fill="#567b6b")
for x, y in [(188, 548), (224, 612), (760, 577), (819, 650)]:
    draw.line([(x, y), (x - 14, y + 62), (x - 7, y + 101)], fill="#2c5145", width=5)
    draw.line([(x - 12, y + 62), (x + 24, y + 36)], fill="#2c5145", width=5)
    draw.ellipse((x - 11, y - 10, x + 11, y + 12), fill="#d87d62")
art.save(Path(__file__).resolve().parents[1] / "assets/sample-art.png")
