"""Fill chapters into crime/guduvanchery/youtube.json from the voice durations: python crime/guduvanchery/youtube_template.py voicedir"""
import json, re, sys
D = "crime/guduvanchery"; V = sys.argv[1]
d = json.load(open(f"{V}/durations.json")); GAP, INTRO = 0.45, 13.0
names = {"01_hook": "இன்று: சிவப்புப் பெட்டி", "02_disclaimer": "முக்கிய குறிப்பு", "03_intro": "நிஷா, லஸ்கர், பகபதி", "04_disappearance": "ஆக்ராவில் பெட்டி, சென்னையில் புகார்",
         "05_clue": "கேமரா பாதை, பூட்டிய வீடு", "06_question": "உங்கள் யூகம் என்ன?", "07_answer": "மணிப்பூர் வரை தேடல், கைது", "08_arrest": "போலீஸ் குற்றச்சாட்டுகள்", "09_court": "வழக்கு இப்போது எங்கே?", "10_ending": "முடிவு"}
t, lines, keys = 0.0, [], [k for k in names]
for i, k in enumerate(keys):
    s = t + (INTRO if i >= 1 else 0)
    if i == 1: lines.append(f"0:{int(t + d[keys[0]]):02d} சேனல் அறிமுகம் | எபிசோட் 20".replace("0:", f"{int((t + d[keys[0]])//60)}:"))
    lines.append(f"{int(s // 60)}:{int(s % 60):02d} {names[k]}"); t += d[k] + GAP
# chapter 0:00 must be first; the intro card line sits between hook and disclaimer
ch = "\n".join(lines); y = json.load(open(f"{D}/youtube.json", encoding="utf-8")); y["description"] = y["description"].replace("{CHAPTERS}", ch)
json.dump(y, open(f"{D}/youtube.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1); print(ch)
