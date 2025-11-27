# HAL-9000 Eye Renderer

High-performance, photo-realistic HAL-9000 eye animation using OpenGL.

Note: The desktop GUI now runs the HAL eye as a separate pop-out window by default. It auto-starts after the splash and can be closed with a right-click inside the eye. You can still launch the renderer standalone for debugging.

Note: The desktop GUI now runs the HAL eye as a separate pop-out window by default. It auto-starts after the splash and can be closed with a right-click inside the eye. You can still launch the renderer standalone for debugging.

## Features

### Realistic Visual Effects

- **Volumetric lighting and bloom** - Multi-pass soft glows creating depth
- **Smooth bezier-based motion** - Cubic easing for organic movement
- **Particle shimmer system** - 60+ particles for subtle sparkles
- **Lens flare simulation** - Multi-layer gradient flares with intensity fade
- **Chromatic aberration** - RGB color separation for optical realism
- **Dynamic aperture iris** - 9-blade asymmetric iris with metallic sheen

### Advanced Animation

- **Breathing cycle** (10s period) with smooth easing
- **Rotating scan sweep** with gradient trails
- **Segmented ring** with wave-based opacity patterns
- **Pulsing outer glow** synced to breathing
- **Real-time particle physics** with orbital drift

### Performance

- Hardware-accelerated OpenGL rendering
- Smooth 60 FPS on modern GPUs
- Efficient multi-layer compositing
- Graceful fallback to canvas rendering

## Installation

### Install OpenGL Dependencies

**Windows:**

```powershell
pip install PyOpenGL PyOpenGL-accelerate numpy
```

**Linux:**

```bash
sudo apt-get install python3-opengl
pip install PyOpenGL PyOpenGL-accelerate numpy
```

**macOS:**

```bash
pip install PyOpenGL PyOpenGL-accelerate numpy
```

Or use the requirements file:

```powershell
pip install -r backend\scr\hal_eye_requirements.txt
```

## Usage

The renderer is started by the main GUI as a pop-out window; no additional configuration needed. Right-click the eye to exit. You can re-open it from the GUI using the "Pop-out Eye" button.

### Standalone Testing

```python
from backend.scr.hal_eye_renderer import create_renderer

# Create renderer
renderer = create_renderer(width=420, height=420)
renderer.initialize()

# Animation loop
import time
last_time = time.time()
while running:
    now = time.time()
    dt = now - last_time
    last_time = now
    
    renderer.update(dt)
    renderer.render()
    # ... swap buffers ...
```

Or run the engine/launcher directly:

```powershell
python backend\scr\run_eye.py --debug
```

### Configuration

```python
renderer = create_renderer()

# Adjust animation parameters
renderer.breath_period = 8.0  # Faster breathing (default: 10.0)
renderer.rotation_speed = 12.0  # Faster rotation (default: 8.0)
renderer.enable_particles = True  # Particle effects (default: True)
renderer.enable_gemini = True  # Gemini-3 advanced effects (default: True)
renderer.max_particles = 100  # More particles (default: 60)

# Color customization (RGBA 0.0-1.0)
renderer.color_core = (1.0, 0.25, 0.25, 1.0)  # Deep red
renderer.color_glow = (1.0, 0.3, 0.3, 0.6)  # Red glow
renderer.color_sweep = (0.37, 0.65, 1.0, 0.8)  # Blue sweep
```

Environment variables (read by the engine/renderer):

- `HAL_EYE_SIZE` (e.g., `520`)
- `HAL_EYE_POP` (`1` to place window top-left)
- `HAL_EYE_VIGNETTE` (0.0–1.0)
- `HAL_EYE_FOLLOW_STRENGTH` (0.0–1.0)

## Technical Details

### Rendering Pipeline

1. **Clear buffer** - Dark background (RGB: 0.008, 0.02, 0.03)
2. **Bezel layers** - 4 concentric rings with transparency
3. **Glass bowl** - Dark crimson gradient base
4. **Volumetric core glow** - Multi-pass radial gradient
5. **Core gradient layers** - 4 concentric circles with breathing pulse
6. **Specular highlight** - Offset white gradient
7. **Rotating sweep** - Triple-layer arc with trails
8. **Outer glow rings** - Pulsing halos
9. **Gemini effects** - Segmented ring, chroma rings, flare, iris blades
10. **Particle system** - Shimmer sparkles with physics

### Easing Functions

- **Cubic ease-in-out** for breathing (smooth organic motion)
- **Sinusoidal** for rotation (constant angular velocity)
- **Wave-based** for opacity patterns (shimmer effect)

### Particle Physics

- Orbital drift around core
- Gentle center pull (98% decay)
- Variable lifespan (0.5-1.5s)
- Smooth fade in/out
- Breathing-responsive radius

## Fallback Behavior

If OpenGL is not available, the GUI falls back to the existing canvas-based renderer with:

- Basic gradient circles
- Stipple-based transparency
- Tkinter arc primitives
- Reduced visual fidelity but full functionality

## Performance Tips

1. **Enable hardware acceleration:**
   
   ```powershell
   pip install PyOpenGL-accelerate
   ```

2. **Reduce particle count** on slower systems:
   
   ```python
   renderer.max_particles = 30
   ```

3. **Disable advanced effects:**
   
   ```python
   renderer.enable_gemini = False
   ```

4. **Lower frame rate** if needed (handled by GUI's after() scheduling)

## Troubleshooting

### OpenGL not loading

- Ensure graphics drivers are up to date
- Check if GPU supports OpenGL 2.0+
- Try software rendering: `set LIBGL_ALWAYS_SOFTWARE=1` (Linux)

### Black screen

- Verify viewport setup matches window size
- Check if blending is enabled
- Ensure projection matrix is set correctly

### Low FPS

- Reduce `max_particles`
- Disable `enable_gemini`
- Check GPU temperature/throttling
- Close other GPU-intensive applications

## Future Enhancements

- [ ] GLSL shader support for real-time effects
- [ ] HDR bloom with proper tone mapping
- [ ] Motion blur for fast movements
- [ ] Perlin noise for organic shimmer
- [ ] Texture-based lens distortion
- [ ] Real-time shadow mapping
- [ ] Procedural iris detail generation
- [ ] Audio-reactive breathing sync

## License

Part of Ragnarok Scanner project. See main LICENSE file.
