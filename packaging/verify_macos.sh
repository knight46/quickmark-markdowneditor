#!/bin/bash
# Run on a Mac with the architecture of the ZIP. No Python or uv is needed.
set -euxo pipefail
export PATH=/usr/bin:/bin:/usr/sbin:/sbin
unset PYTHONPATH PYTHONHOME QT_QPA_PLATFORM
archive=$1
work=$2
mkdir -p "$work"
(cd "$(dirname "$archive")" && shasum -a 256 -c "$(basename "$archive").sha256")
ditto -x -k "$archive" "$work"
app="$work/Quickmark/Quickmark.app"
binary="$app/Contents/MacOS/Quickmark"
test -x "$binary"
test "$(lipo -archs "$binary")" = "$(uname -m)"
codesign --verify --deep --strict "$app"
plist="$app/Contents/Info.plist"
test "$(plutil -extract CFBundleDocumentTypes.0.CFBundleTypeRole raw "$plist")" = Editor
test "$(plutil -extract CFBundleDocumentTypes.0.CFBundleTypeExtensions.0 raw "$plist")" = md

cd "$work"
mkdir -p .local/bin
ln -s "$binary" .local/bin/quickmark
export PATH="$work/.local/bin:$PATH"
quickmark --help | grep -q -- '--export-pdf'
cat > formula.md <<'EOF'
$$
\frac{1}{2} + \sqrt{x}
$$
EOF
cat > mermaid.md <<'EOF'
```mermaid
flowchart LR
    A[打开] --> B[导出]
```
EOF
printf '# Quickmark\n\n中文 PDF 验证。\n\n' > '验证 notes.md'
cat formula.md mermaid.md >> '验证 notes.md'
for sample in formula mermaid '验证 notes'; do
    quickmark --export-pdf "$sample.pdf" "$sample.md"
    test "$(head -c 5 "$sample.pdf")" = '%PDF-'
    LC_ALL=C grep -aEq '/Subtype[[:space:]]*/Image' "$sample.pdf"
done
LC_ALL=C grep -aEq '/Type[[:space:]]*/FontDescriptor' '验证 notes.pdf'
