import os
import webview
import PyInstaller.__main__

print(">>> 正在自动定位浏览器内核依赖...")
# 自动寻找你电脑上 pywebview 隐藏的 lib 依赖文件夹
webview_lib = os.path.join(os.path.dirname(webview.__file__), 'lib')

# 配置精准的打包参数
params = [
    'gui_editor.py',                         # 你的主程序
    '--noconfirm',                           # 覆盖旧文件
    '--onedir',                              # 打包成文件夹模式
    '--windowed',                            # 隐藏黑色的控制台窗口
    '--name=燃油报表工具',
    '--add-data=airports.json;.',            # 附带机场配置
    '--add-data=aircraft_types.json;.',      # 附带机型配置
    f'--add-data={webview_lib};webview/lib', # 【关键】精准带上缺少的 Edge 核心 DLL
]

print(">>> 开始执行打包...")
PyInstaller.__main__.run(params)
print(">>> ✅ 打包完成！请去 dist 文件夹查看。")