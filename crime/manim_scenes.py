"""Manim animations for the crime videos (Tamil labels, dark background, 1280x720).
Render: manim -qh -r 1280,720 --fps 30 crime/manim_scenes.py SceneName   (the crime-manim workflow does this)
Each scene is a full-frame clip that build.py lays over the pictures for its length (plan.json "animations")."""
import random
from manim import *

TA = "Noto Sans Tamil"
BG, WHITE, YEL, RED, GRN, GREY = "#0d0d10", "#f5f5f5", "#ffd633", "#e5333b", "#3fcf7a", "#8a8f98"
config.background_color = BG

def T(s, size=34, color=WHITE, weight=BOLD):
    return Text(s, font=TA, font_size=size, color=color, weight=weight)

def title(s):
    t = T(s, 44, YEL); t.to_edge(UP, buff=0.45); u = Line(LEFT * 3.2, RIGHT * 3.2, color=RED, stroke_width=5).next_to(t, DOWN, buff=0.15); return VGroup(t, u)

class SenjiTimeline1(Scene):       # part 1: from the birthday to the CB-CID transfer (about 14 s)
    def construct(self):
        ttl = title("காலவரிசை"); self.play(Write(ttl), run_time=1.0)
        line = Line(LEFT * 5.6, RIGHT * 5.6, color=GREY, stroke_width=4).shift(DOWN * 0.2); self.play(Create(line), run_time=1.0)
        pts = [("அக் 11", "பிறந்தநாள்", -5.0, YEL), ("அக் 12", "மாயம்\n(அதிகாலை 3 மணி)", -1.7, RED), ("அக் 22", "சிபிசிஐடிக்கு\nமாற்றம்", 1.7, GRN), ("அக் 23", "சிபிசிஐடி\nவிசாரணை", 5.0, WHITE)]
        for d, lab, x, c in pts:
            dot = Dot(RIGHT * x + DOWN * 0.2, radius=0.16, color=c); a = T(d, 30, c).next_to(dot, UP, buff=0.35); b = T(lab, 22, WHITE, NORMAL).next_to(dot, DOWN, buff=0.35)
            self.play(GrowFromCenter(dot), FadeIn(a, shift=DOWN * 0.2), FadeIn(b, shift=UP * 0.2), run_time=1.3)
        note = T("இன்னும் குழந்தை கிடைக்கவில்லை · கைது இல்லை", 30, RED).to_edge(DOWN, buff=0.7); self.play(FadeIn(note), run_time=1.0); self.wait(3.2)

class SenjiTowerDump(Scene):       # part 2: the mobile tower data, 600+ numbers narrowed down (about 13 s)
    def construct(self):
        ttl = title("டவர் டம்ப்"); self.play(Write(ttl), run_time=1.0)
        random.seed(7); towers = [LEFT * 4.2, ORIGIN, RIGHT * 4.2]; ring = VGroup(); dots = VGroup()
        for k, c in enumerate(towers):
            tw = VGroup(Triangle(color=YEL, fill_opacity=1, stroke_width=0).scale(0.22), Circle(radius=1.35, color=YEL, stroke_width=2, stroke_opacity=0.5)).move_to(c + DOWN * 0.3); ring.add(tw)
            for _ in range(38):
                ang, r = random.random() * TAU, 1.2 * random.random() ** 0.5
                dots.add(Dot(c + DOWN * 0.3 + np.array([r * np.cos(ang), r * np.sin(ang), 0]), radius=0.05, color=GREY))
        self.play(FadeIn(ring), run_time=0.8)
        tr = ValueTracker(0); cnt = always_redraw(lambda: T(f"{int(tr.get_value())}+ செல்போன் எண்கள்", 36, WHITE).to_edge(DOWN, buff=0.7))
        self.add(cnt); self.play(LaggedStart(*[FadeIn(d) for d in dots], lag_ratio=0.02), tr.animate.set_value(600), run_time=4.0)
        keep = VGroup(*random.sample(list(dots), 6)); rest = VGroup(*[d for d in dots if d not in keep])
        self.play(rest.animate.set_opacity(0.08), *[d.animate.set_color(RED).scale(2.2) for d in keep], run_time=2.0)
        lab = T("சந்தேகத்துக்குரிய எண்கள் மட்டும் கண்காணிப்பு", 32, RED).next_to(cnt, UP, buff=0.35); self.play(FadeIn(lab), run_time=1.0); self.wait(3.0)

class SenjiFoundNot(Scene):        # part 2: what has and has not been found (about 14 s)
    def construct(self):
        ttl = title("இதுவரை"); self.play(Write(ttl), run_time=1.0)
        L = [("600 போன் எண்கள் ஆய்வு", GRN), ("3 டவர் தரவு", GRN), ("சிசிடிவி காட்சிகள்", GRN), ("தடயவியல் மாதிரிகள்", GRN)]
        R = [("சிறுமி", RED), ("உறுதியான சாட்சி", RED), ("பணம் கேட்ட போன்", RED), ("கைது", RED)]
        hl = T("கிடைத்தது", 34, GRN).move_to(LEFT * 3.3 + UP * 1.5); hr = T("கிடைக்கவில்லை", 34, RED).move_to(RIGHT * 3.3 + UP * 1.5); self.play(FadeIn(hl), FadeIn(hr), run_time=0.8)
        for k in range(4):
            a = VGroup(T("✔", 30, GRN), T(L[k][0], 28, WHITE, NORMAL)).arrange(RIGHT, buff=0.25).move_to(LEFT * 3.3 + UP * (0.6 - 0.9 * k))
            b = VGroup(T("✖", 30, RED), T(R[k][0], 28, WHITE, NORMAL)).arrange(RIGHT, buff=0.25).move_to(RIGHT * 3.3 + UP * (0.6 - 0.9 * k))
            self.play(FadeIn(a, shift=RIGHT * 0.3), FadeIn(b, shift=LEFT * 0.3), run_time=1.1)
        self.wait(3.5)


class TanishqRecovery(Scene):      # tanishq3: stolen vs recovered jewellery, as reported (about 14 s)
    def construct(self):
        ttl = title("நகை கணக்கு (செய்திகள் படி)"); self.play(Write(ttl), run_time=1.0)
        W = 9.0; k = W / 11.384
        base = LEFT * 4.5
        def bar(y, val, col, label):
            r = Rectangle(width=val * k, height=0.7, color=col, fill_color=col, fill_opacity=0.85, stroke_width=0)
            r.move_to(base + RIGHT * (val * k / 2) + UP * y)
            t = T(label, 26, WHITE, NORMAL).next_to(r, UP, buff=0.12).align_to(r, LEFT)
            return r, t
        r1, t1 = bar(1.2, 11.384, RED, "திருடு போனது · 11.384 கிலோ")
        self.play(GrowFromEdge(r1, LEFT), FadeIn(t1), run_time=1.6)
        r2, t2 = bar(-0.3, 5.0, GRN, "முதல் மீட்பு · சுமார் 5 கிலோ")
        self.play(GrowFromEdge(r2, LEFT), FadeIn(t2), run_time=1.3)
        r3, t3 = bar(-1.8, 6.4, GRN, "மலையடிவாரம் · சுமார் 6.4 கிலோ")
        r3.shift(RIGHT * 5.0 * k); t3.shift(RIGHT * 5.0 * k)
        self.play(GrowFromEdge(r3, LEFT), FadeIn(t3), run_time=1.3)
        note = T("இறுதிக் கணக்கு போலீஸ் உறுதிப்படுத்தவில்லை", 26, YELLOW).to_edge(DOWN, buff=0.6)
        self.play(FadeIn(note), run_time=0.8); self.wait(4.5)


class SamayapuramRoute(Scene):     # samayapuram: Trichy to Thoothukudi, about 300 km (about 10 s)
    def construct(self):
        ttl = title("முந்நூறு கிலோமீட்டர் ஓட்டம்"); self.play(Write(ttl), run_time=1.0)
        a = Dot(LEFT * 4.5 + UP * 1.2, radius=0.2, color=YEL); b = Dot(RIGHT * 4.0 + DOWN * 1.6, radius=0.2, color=RED)
        la = T("திருச்சி · சமயபுரம்", 28, YEL).next_to(a, UP, buff=0.3); lb = T("தூத்துக்குடி", 28, RED).next_to(b, DOWN, buff=0.3)
        self.play(FadeIn(a), FadeIn(la), FadeIn(b), FadeIn(lb), run_time=1.0)
        line = DashedLine(a.get_center(), b.get_center(), color=WHITE, dash_length=0.18, stroke_width=4)
        car = Dot(a.get_center(), radius=0.14, color=GRN)
        self.play(Create(line), MoveAlongPath(car, Line(a.get_center(), b.get_center())), run_time=3.0)
        km = T("சுமார் 300 கி.மீ", 40, WHITE).move_to(ORIGIN + UP * 0.2).rotate(-0.35)
        self.play(FadeIn(km), run_time=0.8)
        note = T("சிசிடிவி காட்டிக் கொடுத்தது", 30, GRN).to_edge(DOWN, buff=0.6); self.play(FadeIn(note), run_time=0.8); self.wait(2.0)

class KoodathayiGaps(Scene):       # koodathayi: the gap between deaths shrinks, as reported by the SP (about 10 s)
    def construct(self):
        ttl = title("சாவுகளுக்கு இடையிலான இடைவெளி"); self.play(Write(ttl), run_time=1.0)
        line = Line(LEFT * 5.2, RIGHT * 5.2, color=GREY, stroke_width=4).shift(DOWN * 0.3); self.play(Create(line), run_time=0.8)
        xs = [-5.2, -1.6, 0.8, 2.6]; dots = [Dot(RIGHT * x + DOWN * 0.3, radius=0.18, color=RED) for x in xs]
        gaps = [("6 ஆண்டு", -3.4), ("3 ஆண்டு", -0.4), ("2.5 ஆண்டு", 1.7)]
        self.play(FadeIn(dots[0]), run_time=0.4)
        for i, (g, x) in enumerate(gaps):
            lab = T(g, 30, YEL).move_to(RIGHT * x + UP * 0.7)
            self.play(FadeIn(dots[i + 1], scale=1.6), FadeIn(lab), run_time=0.9)
        note = T("இடைவெளி சுருங்கிக்கொண்டே வந்தது", 32, GRN).to_edge(DOWN, buff=0.7); self.play(FadeIn(note), run_time=0.8); self.wait(2.2)

class ShraddhaLocations(Scene):    # shraddha: the three traces that all pointed to the same area, as reported (about 11 s)
    def construct(self):
        ttl = title("மூணு அடையாளம், ஒரே இடம்"); self.play(Write(ttl), run_time=1.0)
        labels = ["போன் லொகேஷன்", "வங்கிப் பரிவர்த்தனை", "இன்ஸ்டாகிராம் சேட்"]
        ys = [1.4, 0.0, -1.4]
        boxes = []
        for lab, y in zip(labels, ys):
            t = T(lab, 30, WHITE); bx = RoundedRectangle(corner_radius=0.2, width=4.6, height=0.9, color=YEL, stroke_width=3).move_to(LEFT * 3.6 + UP * y)
            t.move_to(bx.get_center()); boxes.append(VGroup(bx, t))
        pin = VGroup(Dot(RIGHT * 3.8, radius=0.3, color=RED), Dot(RIGHT * 3.8, radius=0.12, color=WHITE)); place = T("மெஹ்ராலி பகுதி", 32, RED).next_to(pin, DOWN, buff=0.35)
        self.play(FadeIn(pin, scale=1.4), FadeIn(place), run_time=0.8)
        for b in boxes:
            arrow = Arrow(b.get_right(), pin.get_left(), buff=0.25, color=GRN, stroke_width=5)
            self.play(FadeIn(b, shift=RIGHT * 0.3), GrowArrow(arrow), run_time=0.9)
        note = T("வீட்டை விட்டுப் போனவளின் அடையாளங்கள் அங்கேயே இருந்தன", 28, GRN).to_edge(DOWN, buff=0.6); self.play(FadeIn(note), run_time=0.8); self.wait(2.0)


class GokulrajEvidence(Scene):    # gokulraj: three traces that tied the killing to the accused, as reported (about 11 s)
    def construct(self):
        ttl = title("மூணு தடயம், ஒரே உண்மை"); self.play(Write(ttl), run_time=1.0)
        labels = ["ஜீப் · நம்பர் பிளேட்", "வெள்ளைத் தாள் · கடைக்காரர்", "போன் அழைப்பு · டவர்"]
        ys = [1.4, 0.0, -1.4]
        boxes = []
        for lab, y in zip(labels, ys):
            t = T(lab, 30, WHITE); bx = RoundedRectangle(corner_radius=0.2, width=5.2, height=0.9, color=YEL, stroke_width=3).move_to(LEFT * 3.4 + UP * y)
            t.move_to(bx.get_center()); boxes.append(VGroup(bx, t))
        pin = VGroup(Dot(RIGHT * 3.8, radius=0.3, color=RED), Dot(RIGHT * 3.8, radius=0.12, color=WHITE)); place = T("சங்ககிரி மலைப்பகுதி", 32, RED).next_to(pin, DOWN, buff=0.35)
        self.play(FadeIn(pin, scale=1.4), FadeIn(place), run_time=0.8)
        for b in boxes:
            arrow = Arrow(b.get_right(), pin.get_left(), buff=0.25, color=GRN, stroke_width=5)
            self.play(FadeIn(b, shift=RIGHT * 0.3), GrowArrow(arrow), run_time=0.9)
        note = T("தற்கொலை கதையை உடைத்த தடயங்கள்", 28, GRN).to_edge(DOWN, buff=0.6); self.play(FadeIn(note), run_time=0.8); self.wait(2.0)


class NeerajEvidence(Scene):    # neerajgrover: three slips that gave away the cover-up, as reported (about 11 s)
    def construct(self):
        ttl = title("மூணு தவறு, ஒரே உண்மை"); self.play(Write(ttl), run_time=1.0)
        labels = ["தவறுதலாக எடுத்த அழைப்பு", "இரவல் கார் · பொய்யான பெயர்", "ஒரே ஒரு பூசுன சுவர்"]
        ys = [1.4, 0.0, -1.4]
        boxes = []
        for lab, y in zip(labels, ys):
            t = T(lab, 30, WHITE); bx = RoundedRectangle(corner_radius=0.2, width=5.6, height=0.9, color=YEL, stroke_width=3).move_to(LEFT * 3.2 + UP * y)
            t.move_to(bx.get_center()); boxes.append(VGroup(bx, t))
        pin = VGroup(Dot(RIGHT * 3.9, radius=0.3, color=RED), Dot(RIGHT * 3.9, radius=0.12, color=WHITE)); place = T("மனோர் காட்டுப்பகுதி", 32, RED).next_to(pin, DOWN, buff=0.35)
        self.play(FadeIn(pin, scale=1.4), FadeIn(place), run_time=0.8)
        for b in boxes:
            arrow = Arrow(b.get_right(), pin.get_left(), buff=0.25, color=GRN, stroke_width=5)
            self.play(FadeIn(b, shift=RIGHT * 0.3), GrowArrow(arrow), run_time=0.9)
        note = T("மறைக்க நினைத்தவர்களைக் காட்டிக்கொடுத்த தடயங்கள்", 28, GRN).to_edge(DOWN, buff=0.6); self.play(FadeIn(note), run_time=0.8); self.wait(2.0)


class SalemNineDays(Scene):        # salemtank: from the missing complaint (Aug 22) to the tank (Aug 31), nine days (about 11 s)
    def construct(self):
        ttl = title("ஒன்பது நாள்"); self.play(Write(ttl), run_time=1.0)
        a, b = LEFT * 5.0 + DOWN * 0.2, RIGHT * 5.0 + DOWN * 0.2
        line = Line(a, b, color=GREY, stroke_width=4); self.play(Create(line), run_time=0.8)
        ticks = VGroup(*[Line(UP * 0.12, DOWN * 0.12, color=GREY, stroke_width=3).move_to(a + (b - a) * (k / 9)) for k in range(10)]); self.play(FadeIn(ticks), run_time=0.6)
        d1, d2 = Dot(a, radius=0.18, color=YEL), Dot(b, radius=0.18, color=RED)
        l1 = VGroup(T("ஆக 22", 32, YEL), T("காணவில்லை என்று புகார்", 22, WHITE, NORMAL)).arrange(DOWN, buff=0.15).next_to(d1, UP, buff=0.4)
        l2 = VGroup(T("ஆக 31", 32, RED), T("மாடித் தொட்டியில் உடல்", 22, WHITE, NORMAL)).arrange(DOWN, buff=0.15).next_to(d2, UP, buff=0.4)
        self.play(GrowFromCenter(d1), FadeIn(l1, shift=DOWN * 0.2), run_time=0.9)
        runner = Dot(a, radius=0.12, color=WHITE); tr = ValueTracker(0)
        cnt = always_redraw(lambda: T(f"நாள் {int(tr.get_value())}", 40, WHITE).to_edge(DOWN, buff=0.8))
        self.add(cnt); self.play(runner.animate.move_to(b), tr.animate.set_value(9), run_time=3.6, rate_func=linear)
        self.play(GrowFromCenter(d2), FadeIn(l2, shift=DOWN * 0.2), run_time=0.9)
        self.wait(2.5)

class SalemTraces(Scene):          # salemtank: the three traces that led to the arrests, as reported (about 11 s)
    def construct(self):
        ttl = title("போலீஸ் பிடித்த தடங்கள்"); self.play(Write(ttl), run_time=1.0)
        items = [("கையில் 'கணபதி' பச்சை", YEL), ("தெரு சிசிடிவி காட்சிகள்", GRN), ("தங்கமணியின் போன் பதிவுகள்", GRN)]
        boxes = []
        for k, (txt, c) in enumerate(items):
            b = VGroup(RoundedRectangle(corner_radius=0.15, width=5.6, height=0.9, color=c, stroke_width=4), T(txt, 28, WHITE, NORMAL)); b.move_to(LEFT * 3.0 + UP * (1.3 - 1.4 * k)); boxes.append(b)
        pin = VGroup(Circle(radius=0.55, color=RED, fill_opacity=0.9, stroke_width=0), T("3 பேர்", 30, WHITE)).move_to(RIGHT * 4.2)
        place = T("செவ்வாய் இரவு கைது", 26, RED).next_to(pin, DOWN, buff=0.35)
        self.play(FadeIn(pin, scale=1.4), FadeIn(place), run_time=0.8)
        for b in boxes:
            arrow = Arrow(b.get_right(), pin.get_left(), buff=0.25, color=GRN, stroke_width=5)
            self.play(FadeIn(b, shift=RIGHT * 0.3), GrowArrow(arrow), run_time=0.9)
        self.wait(2.5)
