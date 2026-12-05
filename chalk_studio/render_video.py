#!/usr/bin/env python3
"""Render a script into a silent chalkboard MP4 using Pillow + FFmpeg."""
import argparse, os, re, subprocess, tempfile, random
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

W, H = 1280, 720
BG = (15, 21, 22)
CHALK = (239, 237, 224)
MUTED = (177, 180, 168)

def font(size, bold=False):
    paths = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf",
    ]
    for p in paths:
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()

def split_script(text):
    return [x.strip() for x in re.findall(r"[^.!?]+[.!?]+|[^.!?]+$", text.replace("\n", " ")) if len(x.strip()) > 3][:30]

def classify(text):
    t = text.lower()
    rules = [
        (r"coworker|office|work|boss|task|meeting|colleague", "WORKPLACE", "desk"),
        (r"calendar|time|schedule|month|year|clock|late", "TIME & PRESSURE", "calendar"),
        (r"money|save|salary|dollar|rich|poor|debt|cost", "MONEY", "money"),
        (r"phone|scroll|app|social media|screen", "DIGITAL LIFE", "phone"),
        (r"home|window|evening|house|room|bed|sleep", "PERSONAL SPACE", "home"),
        (r"friend|help|asked|people|family", "RELATIONSHIPS", "people"),
        (r"think|realiz|decid|mind|idea|focused", "INNER THOUGHT", "thought"),
        (r"happy|confident|change|freedom|enjoy|finally|success", "TRANSFORMATION", "sunrise"),
        (r"walk|road|street|went|left|journey", "JOURNEY", "road"),
    ]
    for pattern, label, kind in rules:
        if re.search(pattern, t):
            return label, kind
    return "STORY MOMENT", "symbol"

def chalk_line(draw, xy, width=4, seed=0):
    rng = random.Random(seed)
    draw.line(xy, fill=CHALK, width=width)
    # faint, imperfect companion stroke gives a hand-chalked edge
    jitter = [(x + rng.randint(-2, 2), y + rng.randint(-2, 2)) for x, y in xy]
    draw.line(jitter, fill=(174, 177, 166), width=max(1, width // 2))

def make_ops(kind):
    ops = []
    def line(*pts, w=5): ops.append(("line", pts, w))
    def ellipse(box, w=5): ops.append(("ellipse", box, w))
    def txt(s, x, y, size=28, bold=False): ops.append(("text", s, x, y, size, bold))
    # Consistent lead stick figure, with pose variation by scene.
    ellipse((392, 260, 450, 318), 5)
    if kind == "home":
        line((421, 320), (421, 425)); line((421, 350), (375, 390)); line((421, 350), (466, 390))
        line((421, 425), (460, 470)); line((460, 470), (505, 470)); line((421, 425), (385, 470))
    elif kind in ("thought", "calendar"):
        line((421, 320), (421, 425)); line((421, 350), (375, 390)); line((421, 350), (456, 310)); line((456, 310), (445, 295))
        line((421, 425), (390, 480)); line((421, 425), (455, 480))
    elif kind == "road":
        line((421, 320), (421, 425)); line((421, 350), (380, 390)); line((421, 350), (460, 335))
        line((421, 425), (375, 475)); line((375, 475), (355, 475)); line((421, 425), (470, 455)); line((470, 455), (490, 450))
    else:
        line((421, 320), (421, 425)); line((421, 350), (375, 390)); line((421, 350), (465, 390))
        line((421, 425), (390, 480)); line((421, 425), (455, 480))
    # Ground and scene-specific illustrations.
    line((90, 600), (1190, 600), w=3)
    if kind == "desk":
        line((640, 425), (1080, 425)); line((675, 425), (675, 590)); line((1040, 425), (1040, 590))
        line((750, 425), (750, 345)); line((750, 345), (960, 345)); line((960, 345), (960, 425))
        txt("WORK", 810, 375, 24, True); ellipse((1080, 250, 1180, 350), 4); txt("!", 1118, 265, 56, True)
    elif kind == "calendar":
        line((680, 310), (1080, 310)); line((680, 310), (680, 520)); line((1080, 310), (1080, 520)); line((680, 520), (1080, 520))
        for x in (760, 850, 940):
            for y in (370, 440):
                line((x, y), (x+42, y), w=3)
        txt("NO FREE TIME", 735, 260, 28, True)
    elif kind == "money":
        ellipse((740, 340, 890, 490), 5); txt("$", 785, 365, 72, True)
        ellipse((960, 420, 1060, 520), 4); txt("+", 985, 430, 54, True)
        txt("CHOICES", 800, 535, 24, True)
    elif kind == "phone":
        line((780, 280), (780, 550), w=7); line((780, 280), (980, 280), w=7); line((980, 280), (980, 550), w=7); line((980, 550), (780, 550), w=7)
        for y in (350, 410, 470): ellipse((850, y, 875, y+25), 3)
    elif kind == "home":
        line((650, 590), (650, 300)); line((650, 300), (1110, 300)); line((1110, 300), (1110, 590))
        line((790, 300), (790, 435)); line((970, 300), (970, 435)); line((790, 435), (970, 435))
        ellipse((1020, 340, 1085, 405), 4); txt("HOME", 820, 250, 26, True)
    elif kind == "people":
        ellipse((825, 330, 885, 390), 5); line((855, 392), (855, 510)); line((855, 430), (815, 470)); line((855, 430), (900, 470)); line((855, 510), (825, 565)); line((855, 510), (885, 565))
        txt("?", 680, 280, 54, True)
    elif kind == "thought":
        ellipse((650, 210, 910, 370), 4); txt("THINK", 720, 265, 36, True); ellipse((625, 365, 645, 385), 3)
    elif kind == "road":
        line((650, 600), (850, 300), w=4); line((1050, 600), (850, 300), w=4)
        for y in (410, 480, 545): line((850, y), (850, y+25), w=3)
    elif kind == "sunrise":
        ellipse((870, 280, 1030, 440), 4)
        for x1,y1,x2,y2 in ((950,230,950,190),(840,360,800,360),(1060,360,1100,360),(875,285,845,255),(1025,285,1055,255)):
            line((x1,y1),(x2,y2),w=3)
        txt("A NEW CHAPTER", 750, 500, 30, True)
    else:
        ellipse((730, 300, 900, 460), 4); txt("…", 785, 330, 65, True)
    return ops

def draw_op(draw, op, seed):
    kind = op[0]
    if kind == "line":
        chalk_line(draw, list(op[1]), op[2], seed)
    elif kind == "ellipse":
        draw.ellipse(op[1], outline=CHALK, width=op[2])
        x1,y1,x2,y2=op[1]
        draw.arc((x1+2,y1-1,x2+2,y2+1), 10, 300, fill=(170,174,163), width=max(1,op[2]//2))
    elif kind == "text":
        _,s,x,y,size,bold=op
        draw.text((x,y),s,font=font(size,bold),fill=CHALK,stroke_width=0)

def wrap(draw, text, fnt, max_width):
    words=text.split(); lines=[]; current=""
    for word in words:
        trial=(current+" "+word).strip()
        if draw.textbbox((0,0),trial,font=fnt)[2] > max_width and current:
            lines.append(current); current=word
        else: current=trial
    if current: lines.append(current)
    return lines[:2]

def render_frame(scene, scene_index, frame_progress, caption, total_scenes):
    im=Image.new("RGB",(W,H),BG); d=ImageDraw.Draw(im)
    # Blackboard grain is stable across frames.
    rng=random.Random(17)
    for _ in range(1250):
        x=rng.randrange(W); y=rng.randrange(H)
        v=rng.randrange(20,43); d.point((x,y),fill=(v,v+3,v+2))
    d.rectangle((28,28,W-28,H-28),outline=(48,58,55),width=2)
    d.text((75,62),f"WISE-LAB  /  {scene['label']}",font=font(25,True),fill=(178,181,169))
    ops=scene["ops"]; visible=max(1,int(len(ops)*frame_progress))
    for i,op in enumerate(ops[:visible]):
        draw_op(d,op,scene_index*100+i)
    # Caption plate
    d.rectangle((55,620,1225,690),fill=(7,11,12),outline=(82,86,78),width=1)
    lines=wrap(d,caption,font(25),1100)
    for j,line_text in enumerate(lines):
        d.text((82,632+j*30),line_text,font=font(25),fill=CHALK)
    d.text((1080,78),f"{scene_index+1:02d} / {total_scenes:02d}",font=font(19),fill=MUTED)
    return im

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--output",default="wiselab-chalk-story.mp4")
    ap.add_argument("--seconds",type=float,default=4.0)
    ap.add_argument("--fps",type=int,default=24)
    args=ap.parse_args()
    script=os.environ.get("SCRIPT","").strip()
    if len(script)<10: raise SystemExit("SCRIPT input is empty or too short.")
    sentences=split_script(script)
    if not sentences: raise SystemExit("No usable sentences found in SCRIPT.")
    scenes=[]
    for sentence in sentences:
        label,kind=classify(sentence)
        scenes.append({"label":label,"kind":kind,"caption":sentence,"ops":make_ops(kind)})
    frames_per_scene=max(24,int(args.seconds*args.fps))
    with tempfile.TemporaryDirectory() as tmp:
        for si,scene in enumerate(scenes):
            for fi in range(frames_per_scene):
                # Draw-on reveal, then a short hold for readability.
                p=min(1.0,(fi/frames_per_scene)/0.78)
                frame=render_frame(scene,si,p,scene["caption"],len(scenes))
                frame.save(str(Path(tmp)/f"frame_{si*frames_per_scene+fi:06d}.png"),optimize=False)
        cmd=["ffmpeg","-y","-loglevel","error","-framerate",str(args.fps),"-i",str(Path(tmp)/"frame_%06d.png"),
             "-c:v","libx264","-pix_fmt","yuv420p","-movflags","+faststart",args.output]
        subprocess.run(cmd,check=True)
    print(f"Rendered {len(scenes)} scenes / {len(scenes)*args.seconds:.1f}s to {args.output}")

if __name__=="__main__":
    main()
