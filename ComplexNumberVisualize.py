import matplotlib.pyplot as plt
import numpy as np

# Define a complex number as a point (vector from a origin)
z = 3 + 2j  # this is 3+2i

# We want to see what happens when we multiply by i repeatedly
# i*z = i*(3+2i) = 3i + 2i^2 = 3i - 2 = -2 + 3i

rotations = [z]
for k in range(1, 5):
    rotated = z * (1j ** k)  # 1j is Python's way of writing i
    rotations.append(rotated)

# Extracting real and imaginary parts for plotting
real_parts = [r.real for r in rotations]
imag_parts = [r.imag for r in rotations]

# Ploting as vectors from origin
plt.figure(figsize=(6,6))
for r in rotations:
    plt.arrow(0, 0, r.real, r.imag, head_width=0.2, head_length=0.2, 
              color='blue', alpha=0.6)
plt.scatter(real_parts, imag_parts, color='red')
plt.axhline(0, color='black', linewidth=0.5)
plt.axvline(0, color='black', linewidth=0.5)
plt.grid(True)
plt.xlim(-4, 4)
plt.ylim(-4, 4)
plt.xlabel('Real')
plt.ylabel('Imaginary')
plt.title('Multiplying 3+2i by i repeatedly = Rotating by 90°')
plt.show()
