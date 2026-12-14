-- Seasonal motion curves; native Hyprland 0.57.2 API.
hl.curve("seasonalBloom", { type = "bezier", points = { {0.2, 0.86}, {0.32, 1.1} } })
hl.curve("seasonalFlow", { type = "bezier", points = { {0.22, 0.72}, {0.28, 1.0} } })
hl.curve("seasonalLeaf", { type = "bezier", points = { {0.3, 0.05}, {0.22, 1.0} } })
hl.curve("seasonalFall", { type = "bezier", points = { {0.5, 0.03}, {0.82, 0.55} } })
hl.curve("seasonalIce", { type = "bezier", points = { {0.12, 0.0}, {0.18, 1.0} } })
hl.curve("seasonalSnap", { type = "bezier", points = { {0.55, 0.0}, {0.9, 0.55} } })
hl.curve("seasonalFade", { type = "bezier", points = { {0.25, 0.1}, {0.25, 1.0} } })
