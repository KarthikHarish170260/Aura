# User Experience & 3D Design Specification - Aura

## 1. Design Philosophy
Aura's interface rejects flat, generic corporate dashboards in favor of **modern glassmorphism with spatial depth**. Translucent frosted panels, subtle directional specular highlights, and real-time procedural 3D elements establish an intuitive, ambient health presence that feels like an advanced cybernetic copilot.

---

## 2. Design Tokens & Visual Hierarchy

### 2.1 Color Palette
| Token | Hex Code | Visual Meaning / Purpose |
| :--- | :--- | :--- |
| `bgPrimary` | `#070B14` | Deep obsidian space backdrop |
| `bgSecondary` | `#0D1527` | Elevated glass panel fill |
| `glassBorder` | `#1E293B` | Structural boundary divider |
| `accentCyan` | `#00F0FF` | Primary telemetry, health active state, high-tech glow |
| `accentPurple` | `#8B5CF6` | Voice listening state, screen break indicator |
| `accentGreen` | `#00FF9D` | Optimal posture alignment, goal achieved, ideal ghost |
| `accentAmber` | `#F59E0B` | Mild deviation warning, active streak flame, gold trophies |
| `accentRed` | `#EF4444` | Posture alert, severe slouching, fatigue warning |
| `textPrimary` | `#F8FAFC` | High-contrast readable typography |
| `textSecondary`| `#94A3B8` | Subheaders, metric units, descriptive prose |

### 2.2 Typography Scale
- **Hero Title:** 32 px / Segoe UI Bold (Scene titles, brand)
- **Primary Metric:** 28 px / Segoe UI SemiBold (Numerical values, angles)
- **Section Headers:** 14 px / Segoe UI Bold with +1.0 letter spacing
- **Body & Telemetry:** 12 px / Segoe UI Regular
- **Micro Labels:** 10-11 px / Segoe UI Medium (Caps status indicators)

---

## 3. Procedural 3D Elements Architecture

### 3.1 The 3D "Aura Orb" (Dashboard Center)
- **Geometry:** Procedural tessellated UV Sphere mesh.
- **Materials:** Principled PBR material with dynamic metallic reflection, roughness (0.15), and dynamic emissive factor.
- **State Reactivity:**
  - *Calm Idle:* Ambient cyan `#00F0FF` breathing glow at 1.0 Hz.
  - *Listening:* Shifts to purple `#8B5CF6` with high-frequency particle orbiting.
  - *Speaking:* Audio-reactive expansion driven by live RMS mic energy ($1.0 + 0.45 \times \text{energy}$).
  - *Alert:* Pulsing red `#EF4444` at 3.0 Hz upon slouch detection.
- **Particle Constellation Ring:** 8 orbiting point satellites spinning in 3D depth around the equator.

### 3.2 3D Posture Viewer & Ghost Ideal Mannequin
- **Interactive Orbit:** Mouse drag on viewport adjusts camera yaw and pitch.
- **Live Skeletal Rig:** Procedural sphere joints (head, shoulders, elbows, hips) connected by metallic bone cylinders.
- **Ideal Ghost Baseline:** Translucent green reference mannequin rendered adjacent to the live user pose, allowing instant visual comparison of head protrusion and shoulder drop.

### 3.3 3D Hydration Bottle
- **Vessel:** Translucent procedural glass cylinder with high specular transmission.
- **Fluid Simulation:** Inner liquid cylinder whose height smoothly interpolates with daily fill percentage.
- **Particle Bubbles:** Rising spherical effervescence that animates through the liquid column.

### 3.4 3D Analytics & Extruded Charts
- **Geometry:** Cylindrical and rectangular 3D extruded bars representing 7-day weekly wellness history.
- **Floor Grid:** Dark metallic base grid with perspective depth.
- **2D Toggle:** One-click toggle switch replacing 3D bars with a high-density tabular data view.

### 3.5 3D Break Mode & Ocular Relaxation
- **Breathing Sphere:** Smoothly expands and contracts at 4-second inhalation and 4-second exhalation intervals.
- **Depth-Motion Target:** Ocular relaxation marker translating continuously between $z = -50$ and $z = -500$, simulating 20-foot distance refocusing.

### 3.6 3D Trophy Shelf
- **Shelf:** Brushed titanium metallic pedestal.
- **Badges:** Multi-faceted rotating golden, cyan, and violet medallions with continuous yaw animation.

---

## 4. Accessibility & Fallback Modes
1. **Reduce Motion Mode (`ui.reduce_motion = true`):**
   - Disables continuous particle orbiting, hover bobbing, and camera sweeps.
   - Replaces animations with instant transitions.
2. **Low-Graphics 2D Mode (`ui.low_graphics_mode = true`):**
   - Completely suspends the Qt Quick 3D render thread.
   - Surfaces `Fallback2D.qml`, a lightweight high-contrast 2D glass HUD designed for legacy or integrated GPUs.
3. **Automatic Fallback Sentinel:**
   - If rendering frame rate drops below 20 FPS for 5 consecutive seconds, Aura automatically activates 2D fallback with a toast notification to prevent system lag.
