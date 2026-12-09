# AGEssay4

四级作文与英译写作练习工具。支持四级作文和中译英练习、照片 OCR 校对、AI 点评、成绩历史和 PDF 报告。仓库包含 Windows 1.6.0 和 Android 1.0.0 源码。

## Windows

使用 Python 3.12 或 3.13。在仓库根目录运行以下命令。

    python -m pip install -r source/requirements.txt
    python source/app.py

可从界面选择社区 AI Horde 或自己配置的兼容服务。社区批改会把提交的文字发送给所选服务，本地 OCR 单独处理图像。数据默认写入当前 Windows 用户应用数据目录的 AGEssay4 子目录，可用 AGESSAY_HOME 指定其他目录。

Windows 打包配置在 build/AGEssay.spec。安卓构建说明在 android/README.md。

公开版提供基础评分规则和用户自建题目入口。真题、评分样文、个人记录和签名材料不随源码分发。

应用源码沿用 AGPL-3.0-or-later。第三方字体、词典和模型的来源和许可见 THIRD_PARTY.md 及对应资源目录。
