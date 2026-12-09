# Third-party components

AGEssay uses unmodified dynamically linked PySide6 / Qt (LGPLv3/GPLv3/commercial terms), Python (PSF), PyInstaller (GPL with distribution exception), RapidOCR (Apache-2.0), ONNX Runtime (MIT), NumPy (BSD), OpenCV (Apache-2.0), Pillow (HPND), pyspellchecker (MIT), python-docx (MIT), and PyMuPDF / MuPDF (AGPLv3 or commercial terms).

This delivery includes the complete AGEssay source under source/. To comply with the AGPL dependency, the AGEssay application source is provided under AGPL-3.0-or-later. No commercial relicensing of MuPDF/Qt is included. CET materials and scoring examples are excluded from the public repository.

Upstream source and license locations:
- https://code.qt.io/cgit/pyside/pyside-setup.git/
- https://code.qt.io/cgit/qt/qtbase.git/
- https://github.com/pymupdf/PyMuPDF
- https://github.com/ArtifexSoftware/mupdf
- https://github.com/RapidAI/RapidOCR
- https://github.com/microsoft/onnxruntime
- https://github.com/opencv/opencv
- https://github.com/numpy/numpy
- https://github.com/python-pillow/Pillow
- https://github.com/barrust/pyspellchecker
- https://github.com/python-openxml/python-docx
- https://github.com/pyinstaller/pyinstaller

No modified Qt or MuPDF libraries are distributed in this source repository.


PP-OCRv5 中英文 mobile 模型：RapidAI/RapidOCR，Apache-2.0，来源与校验见 assets/ocr/SOURCES.md。

SymSpellPy MIT 与 LanguageTool 英文规则 LGPL 2.1+：源文件及许可证位于 assets/language。基础规则导出脚本位于 build/extract_grammar.py。完整原 XML 位于对应资源目录。


ReportLab：BSD，PDF 排版。PDF 使用系统微软雅黑与 Calibri，并嵌入所需字形；无系统中文字体时使用 PyMuPDF 的 DroidSansFallback，Apache 2.0。知识库归档资料版权属于教育考试院、广东外语外贸大学南国商学院、批改网，仅作可追溯教学参考，非官方实考成绩。

Adobe Source Serif 4 regular/semibold: SIL Open Font License 1.1, https://github.com/adobe-fonts/source-serif ; license bundled at assets/fonts/LICENSE.md. PDF English uses these embedded fonts; Chinese regular/bold uses installed Windows fonts.
