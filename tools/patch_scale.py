"""Patch AndroidSurfaceView.onMeasure to stretch the centred 1024x600 viewport
across an ultra-wide screen via View.setScaleX (no native change needed)."""
import re

p = r'dec175f\smali\com\popcap\SexyAppFramework\AndroidSurfaceView.smali'
s = open(p, encoding='utf-8').read()

start = s.index('.method protected onMeasure(II)V')
end = s.index('.end method', start) + len('.end method')
block = s[start:end]

if 'setScaleX' in block:
    print('already patched')
    raise SystemExit(0)

block2 = block.replace('.locals 2', '.locals 3', 1)

old = """    :cond_0
    invoke-super {p0, p1, p2}, Landroid/opengl/GLSurfaceView;->onMeasure(II)V
"""
new = """    :cond_0
    invoke-super {p0, p1, p2}, Landroid/opengl/GLSurfaceView;->onMeasure(II)V

    invoke-virtual {p0}, Lcom/popcap/SexyAppFramework/AndroidSurfaceView;->getMeasuredHeight()I

    move-result v0

    if-lez v0, :cond_1

    invoke-virtual {p0}, Lcom/popcap/SexyAppFramework/AndroidSurfaceView;->getMeasuredWidth()I

    move-result v1

    int-to-float v1, v1

    int-to-float v0, v0

    const v2, 0x3fda740e

    mul-float/2addr v0, v2

    div-float/2addr v1, v0

    invoke-virtual {p0, v1}, Lcom/popcap/SexyAppFramework/AndroidSurfaceView;->setScaleX(F)V

    :cond_1
"""
assert block2.count(old) == 1, block2.count(old)
block2 = block2.replace(old, new)

s = s[:start] + block2 + s[end:]
open(p, 'w', encoding='utf-8').write(s)
print('patched onMeasure with setScaleX')
