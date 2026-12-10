"""T02 - Manim: 36 s science explainer 'Vì sao bầu trời màu xanh?' (1080p30, CPU)."""
from manim import *

FONT = "DejaVu Sans"  # has full Vietnamese glyph coverage


class SkyBlue(Scene):
    def construct(self):
        self.camera.background_color = "#0b1d33"
        title = Text("Vì sao bầu trời màu xanh?", font=FONT, weight=BOLD).scale(0.9)
        self.play(Write(title), run_time=2.5)
        self.wait(1.5)
        self.play(title.animate.scale(0.55).to_edge(UP), run_time=1)

        sun = Circle(radius=0.8, color=YELLOW, fill_opacity=1).shift(LEFT * 5.2 + UP * 1.5)
        sun_label = Text("Mặt Trời", font=FONT).scale(0.4).next_to(sun, DOWN)
        earth = Arc(radius=7, start_angle=PI / 2 - 0.5, angle=1.0, color=BLUE_E, stroke_width=14).shift(DOWN * 9.8)
        atmo = Text("Khí quyển (N₂, O₂)", font=FONT).scale(0.45).shift(DOWN * 2.2)
        self.play(FadeIn(sun, scale=0.5), FadeIn(sun_label), Create(earth), FadeIn(atmo), run_time=2)

        colors = [RED, ORANGE, YELLOW, GREEN, BLUE, PURPLE]
        rays = VGroup(*[
            Line(sun.get_right(), sun.get_right() + RIGHT * 4.2 + DOWN * (0.25 * i - 0.6), color=c, stroke_width=5)
            for i, c in enumerate(colors)
        ])
        cap1 = Text("Ánh sáng trắng = nhiều màu trộn lại", font=FONT).scale(0.5).to_edge(DOWN)
        self.play(LaggedStart(*[Create(r) for r in rays], lag_ratio=0.15), FadeIn(cap1), run_time=3)
        self.wait(2)

        molecules = VGroup(*[Dot(point=[x, y, 0], radius=0.06, color=WHITE)
                             for x, y in [(0.2, 0.8), (0.9, 0.2), (1.5, 0.9), (2.1, 0.1), (2.6, 0.7), (0.6, -0.4), (1.8, -0.5)]])
        self.play(FadeIn(molecules, lag_ratio=0.1), run_time=1.5)

        blue_ray, purple_ray = rays[4], rays[5]
        scatter = VGroup()
        for m in molecules:
            for ang in (0, 1.2, 2.4, 3.6, 4.8):
                scatter.add(Arrow(m.get_center(), m.get_center() + 0.7 * np.array([np.cos(ang), np.sin(ang), 0]),
                                  buff=0, color=BLUE_B, stroke_width=3, max_tip_length_to_length_ratio=0.25))
        cap2 = Text("Phân tử khí tán xạ ánh sáng xanh mạnh nhất", font=FONT).scale(0.5).to_edge(DOWN)
        self.play(FadeTransform(cap1, cap2), Indicate(blue_ray, color=BLUE, scale_factor=1.05), run_time=2)
        self.play(LaggedStart(*[GrowArrow(a) for a in scatter], lag_ratio=0.03), run_time=3.5)
        self.wait(1.5)

        formula = Text("I ∝ 1/λ⁴", font=FONT, color=BLUE_A).scale(0.9).to_corner(UR, buff=0.9).shift(DOWN * 0.8)
        box = SurroundingRectangle(formula, color=BLUE_A, buff=0.2)
        cap3 = Text("Bước sóng ngắn hơn → tán xạ mạnh hơn (Rayleigh)", font=FONT).scale(0.48).to_edge(DOWN)
        self.play(Write(formula), Create(box), FadeTransform(cap2, cap3), run_time=2.5)
        self.wait(2.5)

        sky = Rectangle(width=16, height=9, fill_color="#3d8bfd", fill_opacity=0.0, stroke_width=0)
        self.add(sky)
        sky.set_z_index(-1)
        cap4 = Text("Kết quả: khắp bầu trời ngập ánh sáng xanh", font=FONT).scale(0.5).to_edge(DOWN)
        self.play(sky.animate.set_fill(opacity=0.55), FadeTransform(cap3, cap4), run_time=3)
        self.wait(2)
        self.play(*[FadeOut(m) for m in self.mobjects], run_time=1.5)
        end = Text("Khoa học mỗi ngày", font=FONT, weight=BOLD).scale(0.8)
        self.play(FadeIn(end, shift=UP), run_time=1.5)
        self.wait(1.5)
