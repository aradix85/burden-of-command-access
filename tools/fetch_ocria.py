r"""Put the recogniser that reads the game's pictures into mod\ocria, in the versions named here.

    py -3.12 tools\fetch_ocria.py

About 100 MB, so it stays out of git, but it goes along with the mod: the player fetches nothing.
Raise a version only after measuring again what it reads; reports\spel.md, `The built-in
encyclopedia is images, not text`, has the figures and what its licence asks.
"""
import base64
import hashlib
import io
import os
import shutil
import sys
import urllib.request
import zipfile

THERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'mod', 'ocria')
PACKAGE = ('https://files.pythonhosted.org/packages/90/56/'
           '6e2804046a922e5b0c35f1ce1d073d272fc3748cb715b4e25ed542ae72fd/'
           'liteparse-2.26.0-cp310-abi3-win_amd64.whl')
PACKAGE_SHA256 = '367ed0d5eb2b8f0c9d44d04f2f88ae2d5ffba28928cdb54ab9f95393a63db4ac'
MODELS = 'ocria-nano@1.5.2'  # the package itself checks what it fetches; its licence is among it
NOT_NEEDED = ('tablenet.onnx', 'tablenet_axial.bin')  # finds tables in documents
LICENCES = {
    'liteparse.txt': 'https://raw.githubusercontent.com/run-llama/liteparse/main/LICENSE',
    'onnxruntime.txt': 'https://raw.githubusercontent.com/microsoft/onnxruntime/v1.31.1/LICENSE',
    'pdfium.txt': 'https://pdfium.googlesource.com/pdfium/+/refs/heads/main/LICENSE?format=TEXT'}


def fetched(url):
    with urllib.request.urlopen(url) as answer:
        content = answer.read()
    return base64.b64decode(content) if url.endswith('format=TEXT') else content


def main():
    wheel = fetched(PACKAGE)
    if hashlib.sha256(wheel).hexdigest() != PACKAGE_SHA256:
        sys.exit('the package is not the one that was measured')
    shutil.rmtree(THERE, ignore_errors=True)
    with zipfile.ZipFile(io.BytesIO(wheel)) as package:
        package.extractall(THERE, [name for name in package.namelist() if name.startswith('liteparse/')])
    os.makedirs(os.path.join(THERE, 'licences'))
    for name, url in LICENCES.items():
        with open(os.path.join(THERE, 'licences', name), 'wb') as file:
            file.write(fetched(url))
    os.environ['LITEPARSE_MODEL_DIR'] = os.path.abspath(THERE)
    sys.path.insert(0, THERE)
    from liteparse import models
    models.pull(MODELS)
    for name in NOT_NEEDED:
        os.remove(os.path.join(THERE, 'ocria-nano', name))


if __name__ == '__main__':
    main()
