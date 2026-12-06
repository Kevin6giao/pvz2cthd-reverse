"""Revert the setScaleX stretch (it breaks touch dispatch on SurfaceView) and the
Diag network-type hack; keep only the de-cloudinject change."""
p = r'dec175f\smali\com\popcap\SexyAppFramework\AndroidSurfaceView.smali'
s = open(p, encoding='utf-8').read()
start = s.index('.method protected onMeasure(II)V')
end = s.index('.end method', start) + len('.end method')
block = s[start:end]

stretch = """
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
if 'setScaleX' in block:
    block2 = block.replace(stretch, '')
    block2 = block2.replace('.locals 3', '.locals 2', 1)
    s = s[:start] + block2 + s[end:]
    open(p, 'w', encoding='utf-8').write(s)
    print('setScaleX reverted')
else:
    print('no setScaleX found')

# revert Diag network-type override
p2 = r'dec175f\smali\com\popcap\SexyAppFramework\AndroidGameApp.smali'
s2 = open(p2, encoding='utf-8').read()
hack = """    # NETOFF2
    const-string v2, "NONE"

    return-object v2

"""
if hack in s2:
    s2 = s2.replace(hack, '')
    open(p2, 'w', encoding='utf-8').write(s2)
    print('Diag override reverted')
else:
    print('no Diag override')
