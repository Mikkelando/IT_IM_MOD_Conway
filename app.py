import os
import datetime
import subprocess
from flask import Flask, render_template, request, jsonify
from PIL import Image, ImageDraw, ImageFont

app = Flask(__name__)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
OUTPUT_DIR = os.path.join(BASE_DIR, "output")
os.makedirs(OUTPUT_DIR, exist_ok=True)

BG_COLOR = (26, 26, 46)
CELL_COLOR = (0, 212, 170)
GRID_COLOR = (42, 42, 74)
DEAD_COLOR = (30, 30, 55)


def render_frame(grid, cell_px=16):
    rows = len(grid)
    cols = len(grid[0]) if rows else 0
    w = cols * cell_px
    h = rows * cell_px
    img = Image.new("RGB", (w, h), BG_COLOR)
    draw = ImageDraw.Draw(img)

    for r in range(rows):
        for c in range(cols):
            x0 = c * cell_px
            y0 = r * cell_px
            x1 = x0 + cell_px - 1
            y1 = y0 + cell_px - 1
            fill = CELL_COLOR if grid[r][c] else DEAD_COLOR
            draw.rectangle([x0, y0, x1, y1], fill=fill, outline=GRID_COLOR)
    return img


def render_chart(pop_history, grid_rows=30, grid_cols=40):
    W, H = 660, 280
    padL, padR, padT, padB = 56, 20, 38, 44
    gw = W - padL - padR
    gh = H - padT - padB

    img = Image.new("RGB", (W, H), (15, 15, 26))
    d = ImageDraw.Draw(img)

    try:
        font = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 12)
        font_sm = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 10)
        font_title = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 14)
    except (OSError, IOError):
        font = ImageFont.load_default()
        font_sm = font
        font_title = font

    max_pop = max(pop_history) if pop_history else 1
    min_pop = min(pop_history) if pop_history else 0
    avg_pop = sum(pop_history) / len(pop_history) if pop_history else 0
    cur_pop = pop_history[-1] if pop_history else 0
    total_gens = len(pop_history) - 1


    y_ticks = 5
    y_step = max(1, -(-max_pop // y_ticks // 5) * 5)  # ceil division to nearest 5
    y_max = max(y_step * y_ticks, max_pop, 1)


    title = f"Population Over Generations  |  Grid: {grid_rows}x{grid_cols}  |  Gens: {total_gens}"
    tw = d.textlength(title, font=font_title) if hasattr(d, "textlength") else len(title) * 7
    d.text(((W - tw) / 2, 10), title, fill=(200, 200, 200), font=font_title)

   
    for i in range(y_ticks + 1):
        val = round((y_max / y_ticks) * i)
        y = padT + gh - int((i / y_ticks) * gh)
        line_color = (50, 50, 80) if i == 0 else (30, 30, 52)
        d.line([(padL, y), (padL + gw, y)], fill=line_color, width=1)
        d.text((padL - 8, y - 6), str(val), fill=(120, 120, 120), font=font_sm, anchor="ra")

  
    x_tick_count = min(total_gens, 10) if total_gens > 0 else 0
    x_step = max(1, total_gens // x_tick_count) if x_tick_count > 0 else 1
    for g in range(0, total_gens + 1, x_step):
        x = padL + int((g / max(total_gens, 1)) * gw)
        d.line([(x, padT), (x, padT + gh)], fill=(30, 30, 52), width=1)
        d.text((x, padT + gh + 6), str(g), fill=(120, 120, 120), font=font_sm, anchor="ma")

   
    d.line([(padL, padT), (padL, padT + gh)], fill=(60, 60, 100), width=2)
    d.line([(padL, padT + gh), (padL + gw, padT + gh)], fill=(60, 60, 100), width=2)

    d.text((padL + gw // 2, H - 10), "Generation", fill=(140, 140, 140), font=font_sm, anchor="ma")
    
    for ci, ch in enumerate("Alive"):
        d.text((6, padT + gh // 2 - 20 + ci * 12), ch, fill=(140, 140, 140), font=font_sm)

    def y_coord(val):
        return padT + gh - int((val / y_max) * gh)

    
    avg_y = y_coord(avg_pop)
    for sx in range(padL, padL + gw, 10):
        d.line([(sx, avg_y), (min(sx + 5, padL + gw), avg_y)], fill=(255, 159, 67), width=1)

   
    min_y = y_coord(min_pop)
    for sx in range(padL, padL + gw, 8):
        d.line([(sx, min_y), (min(sx + 4, padL + gw), min_y)], fill=(255, 68, 102), width=1)

    
    max_y = y_coord(max_pop)
    for sx in range(padL, padL + gw, 8):
        d.line([(sx, max_y), (min(sx + 4, padL + gw), max_y)], fill=(84, 160, 255), width=1)

    # заполение под графиком 
    if len(pop_history) >= 2:
        points = []
        for i, v in enumerate(pop_history):
            x = padL + int((i / max(total_gens, 1)) * gw)
            y = y_coord(v)
            points.append((x, y))
        fill_pts = points + [(points[-1][0], padT + gh), (padL, padT + gh)]
        d.polygon(fill_pts, fill=(0, 212, 170, 20))

    
    if len(pop_history) >= 2:
        for i in range(len(pop_history) - 1):
            x1 = padL + int((i / max(total_gens, 1)) * gw)
            x2 = padL + int(((i + 1) / max(total_gens, 1)) * gw)
            y1 = y_coord(pop_history[i])
            y2 = y_coord(pop_history[i + 1])
            d.line([(x1, y1), (x2, y2)], fill=(0, 212, 170), width=2)

   
    if pop_history:
        lx = padL + gw
        ly = y_coord(cur_pop)
        d.ellipse([lx - 5, ly - 5, lx + 5, ly + 5], fill=(0, 212, 170), outline=(255, 255, 255))

    
    lbx, lby = padL + gw - 168, padT + 6
    d.rectangle([lbx, lby, lbx + 164, lby + 72], fill=(15, 15, 26), outline=(50, 50, 80))
    legend = [
        ((0, 212, 170), f"Current: {cur_pop}"),
        ((255, 159, 67), f"Avg: {avg_pop:.1f}"),
        ((84, 160, 255), f"Max: {max_pop}"),
        ((255, 68, 102), f"Min: {min_pop}"),
    ]
    for li, (col, txt) in enumerate(legend):
        ly = lby + 10 + li * 16
        d.line([(lbx + 8, ly), (lbx + 26, ly)], fill=col, width=2)
        d.text((lbx + 30, ly - 5), txt, fill=(200, 200, 200), font=font_sm)

    return img


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/save", methods=["POST"])
def save():
    data = request.json
    frames = data["frames"]           
    cell_px = data.get("cellSize", 16)
    make_video = data.get("video", False)

    if not frames:
        return jsonify(success=False, error="No frames to save")

    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    run_name = f"run_{ts}"
    run_dir = os.path.join(OUTPUT_DIR, run_name)
    os.makedirs(run_dir, exist_ok=True)

    images = []
    for i, grid in enumerate(frames):
        img = render_frame(grid, cell_px)
        img.save(os.path.join(run_dir, f"frame_{i:04d}.png"))
        images.append(img)


    pop_history = data.get("popHistory", [])
    if pop_history:
        chart_img = render_chart(pop_history, data.get("gridRows", 30), data.get("gridCols", 40))
        chart_img.save(os.path.join(run_dir, "population_chart.png"))

    video_file = None
    if make_video and len(images) > 1:
        video_file = os.path.join(run_dir, "simulation.gif")
       
        gif_frames = []
        for im in images:
            frame = im.quantize(colors=64, method=2)
            gif_frames.append(frame)
        gif_frames[0].save(
            video_file,
            save_all=True,
            append_images=gif_frames[1:],
            duration=150,
            loop=0,
            disposal=2,
            optimize=False,
        )
        
        try:
            mp4_path = os.path.join(run_dir, "simulation.mp4")
            subprocess.run(
                [
                    "ffmpeg", "-y",
                    "-framerate", "8",
                    "-i", os.path.join(run_dir, "frame_%04d.png"),
                    "-c:v", "libx264",
                    "-pix_fmt", "yuv420p",
                    "-vf", "pad=ceil(iw/2)*2:ceil(ih/2)*2",
                    mp4_path,
                ],
                capture_output=True,
                timeout=30,
            )
            if os.path.exists(mp4_path) and os.path.getsize(mp4_path) > 0:
                video_file = mp4_path
        except (FileNotFoundError, subprocess.TimeoutExpired):
            pass  # окей:(

    return jsonify(
        success=True,
        path=run_dir,
        runName=run_name,
        frameCount=len(images),
        videoPath=video_file,
    )


if __name__ == "__main__":
    print(f"Frames will be saved to: {OUTPUT_DIR}")
    app.run(debug=True, host="127.0.0.1", port=8080)
