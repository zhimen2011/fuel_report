import json
import os
import shutil
import webview
import tkinter as tk
from tkinter import filedialog
from pathlib import Path

# 尝试导入主程序逻辑
try:
    from main import run_pipeline
    from config import INPUT_DIR, OUTPUT_DIR, OUTPUT_FILE_NAME
except ImportError:
    # 防止因路径问题导致 GUI 无法启动
    INPUT_DIR = Path("input")
    OUTPUT_DIR = Path("output")
    OUTPUT_FILE_NAME = "报告.xlsx"

HTML_CONTENT = """
<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <title>燃油报表综合管理工具</title>
    <style>
        body { font-family: 'Microsoft YaHei', sans-serif; margin: 0; background-color: #f0f2f5; color: #333; }
        .header { background-color: #001529; color: white; padding: 15px 25px; display: flex; justify-content: space-between; align-items: center; }
        .header h2 { margin: 0; font-size: 1.1rem; }
        .container { padding: 20px; max-width: 1100px; margin: 0 auto; }
        .tabs { display: flex; background: #fff; padding: 0 10px; border-radius: 8px 8px 0 0; border-bottom: 1px solid #e8e8e8; }
        .tab { padding: 14px 24px; cursor: pointer; border: none; background: none; font-size: 14px; color: #666; }
        .tab.active { color: #1890ff; font-weight: bold; border-bottom: 2px solid #1890ff; }
        .panel { display: none; background: white; padding: 25px; border-radius: 0 0 8px 8px; box-shadow: 0 2px 8px rgba(0,0,0,0.06); }
        .panel.active { display: block; }
        
        /* 运行面板样式 */
        .file-grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 20px; margin-bottom: 30px; }
        .file-card { border: 1px solid #f0f0f0; padding: 20px; border-radius: 8px; text-align: center; background: #fafafa; }
        .file-card h4 { margin: 0 0 10px 0; color: #555; }
        .status-tag { display: inline-block; padding: 2px 8px; border-radius: 4px; font-size: 12px; margin-bottom: 15px; }
        .status-ready { background: #f6ffed; color: #52c41a; border: 1px solid #b7eb8f; }
        .status-missing { background: #fff1f0; color: #f5222d; border: 1px solid #ffa39e; }
        
        /* 表格样式 */
        table { width: 100%; border-collapse: collapse; font-size: 13px; }
        th, td { padding: 12px; border: 1px solid #f0f0f0; text-align: left; }
        th { background: #fafafa; }
        input[type="text"] { width: 100%; padding: 6px; border: 1px solid #d9d9d9; border-radius: 4px; box-sizing: border-box; }
        
        /* 按钮样式 */
        .btn { padding: 8px 16px; border-radius: 4px; cursor: pointer; border: 1px solid #d9d9d9; transition: 0.3s; font-size: 14px; }
        .btn-primary { background: #1890ff; color: white; border-color: #1890ff; width: 100%; padding: 12px; font-size: 16px; font-weight: bold; }
        .btn-primary:hover { background: #40a9ff; }
        .btn-upload { background: #fff; color: #1890ff; border-color: #1890ff; }
        .btn-del { color: #ff4d4f; border: none; background: none; }
        
        #log-area { background: #000; color: #00ff00; padding: 15px; border-radius: 4px; height: 150px; overflow-y: auto; font-family: monospace; font-size: 12px; margin-top: 20px; }
    </style>
</head>
<body>
    <div class="header">
        <h2>✈️ 燃油报表系统 - 综合管理后台</h2>
        <div id="app-status" style="font-size: 12px; color: #888;">系统就绪</div>
    </div>
    
    <div class="container">
        <div class="tabs">
            <button class="tab active" onclick="switchTab('run')">🚀 任务执行</button>
            <button class="tab" onclick="switchTab('airports')">📍 机场配置</button>
            <button class="tab" onclick="switchTab('aircrafts')">🛩️ 机型配置</button>
        </div>

        <div id="run-panel" class="panel active">
            <div class="file-grid">
                <div class="file-card">
                    <h4>航班动态</h4>
                    <div id="status-flight" class="status-tag status-missing">未就绪</div>
                    <button class="btn btn-upload" onclick="uploadFile('flight')">选择并上传</button>
                </div>
                <div class="file-card">
                    <h4>实际油量</h4>
                    <div id="status-fuel" class="status-tag status-missing">未就绪</div>
                    <button class="btn btn-upload" onclick="uploadFile('fuel')">选择并上传</button>
                </div>
                <div class="file-card">
                    <h4>QAR 数据</h4>
                    <div id="status-qar" class="status-tag status-missing">未就绪</div>
                    <button class="btn btn-upload" onclick="uploadFile('qar')">选择并上传</button>
                </div>
            </div>
            
            <button id="run-btn" class="btn btn-primary" onclick="runPipeline()">开始生成报表生成 (报告.xlsx)</button>
            
            <div id="log-area">
                <div>[系统] 等待上传原始数据文件...</div>
            </div>
        </div>

        <div id="airports-panel" class="panel">
            <table id="airports-table">
                <thead><tr><th>中文名</th><th>别名</th><th>IATA</th><th>ICAO</th><th>城市</th><th>操作</th></tr></thead>
                <tbody></tbody>
            </table>
            <div style="margin-top:15px; display:flex; justify-content: space-between;">
                <button class="btn" onclick="addAirportRow()">+ 新增机场</button>
                <button class="btn btn-primary" style="width:auto;" onclick="saveAirports()">保存机场数据</button>
            </div>
        </div>

        <div id="aircrafts-panel" class="panel">
            <table id="aircrafts-table">
                <thead><tr><th>机号 (Tail)</th><th>机型 (Type)</th><th>操作</th></tr></thead>
                <tbody></tbody>
            </table>
            <div style="margin-top:15px; display:flex; justify-content: space-between;">
                <button class="btn" onclick="addAircraftRow()">+ 新增机型</button>
                <button class="btn btn-primary" style="width:auto;" onclick="saveAircrafts()">保存机型数据</button>
            </div>
        </div>
    </div>

    <script>
        function switchTab(tabId) {
            document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
            document.querySelectorAll('.panel').forEach(p => p.classList.remove('active'));
            event.target.classList.add('active');
            document.getElementById(tabId + '-panel').classList.add('active');
            if(tabId === 'run') refreshFileStatus();
        }

        function addLog(msg) {
            const log = document.getElementById('log-area');
            const div = document.createElement('div');
            div.textContent = `[${new Date().toLocaleTimeString()}] ${msg}`;
            log.appendChild(div);
            log.scrollTop = log.scrollHeight;
        }

        // 文件状态刷新
        function refreshFileStatus() {
            pywebview.api.check_files().then(res => {
                updateStatus('flight', res.flight);
                updateStatus('fuel', res.fuel);
                updateStatus('qar', res.qar);
            });
        }

        function updateStatus(id, exists) {
            const el = document.getElementById('status-' + id);
            el.className = 'status-tag ' + (exists ? 'status-ready' : 'status-missing');
            el.textContent = exists ? '已就绪' : '未就绪';
        }

        function uploadFile(type) {
            pywebview.api.upload_file(type).then(res => {
                if(res.success) {
                    addLog(`文件上传成功: ${res.filename}`);
                    refreshFileStatus();
                }
            });
        }

        function runPipeline() {
            const btn = document.getElementById('run-btn');
            btn.disabled = true;
            btn.textContent = '计算中，请稍候...';
            addLog('>>> 开始执行计算程序...');
            
            pywebview.api.execute_pipeline().then(res => {
                btn.disabled = false;
                btn.textContent = '开始生成报表生成 (报告.xlsx)';
                if(res.success) {
                    addLog(`✅ 处理完成！输出文件: ${res.output}`);
                    alert('报表生成成功！');
                } else {
                    addLog(`❌ 运行失败: ${res.error}`);
                    alert('运行出错，请查看日志');
                }
            });
        }

        // 初始化加载数据
        window.addEventListener('pywebviewready', function() {
            refreshFileStatus();
            pywebview.api.load_airports().then(renderAirports);
            pywebview.api.load_aircrafts().then(renderAircrafts);
        });

        // 机场和机型渲染函数
        function renderAirports(data) {
            const tbody = document.querySelector('#airports-table tbody');
            tbody.innerHTML = '';
            data.forEach(item => addAirportRow(item['中文名'], (item['别名'] || []).join(','), item['IATA'], item['ICAO'], item['城市']));
        }
        function addAirportRow(cn='', al='', ia='', ic='', ct='') {
            const tr = document.createElement('tr');
            tr.innerHTML = `<td><input type="text" value="${cn}"></td><td><input type="text" value="${al}"></td><td><input type="text" value="${ia}"></td><td><input type="text" value="${ic}"></td><td><input type="text" value="${ct}"></td><td><button class="btn-del" onclick="this.parentElement.parentElement.remove()">删除</button></td>`;
            document.querySelector('#airports-table tbody').appendChild(tr);
        }
        function saveAirports() {
            const data = Array.from(document.querySelectorAll('#airports-table tbody tr')).map(tr => {
                const ips = tr.querySelectorAll('input');
                return { "中文名": ips[0].value, "别名": ips[1].value.split(','), "IATA": ips[2].value, "ICAO": ips[3].value, "城市": ips[4].value };
            });
            pywebview.api.save_airports(data).then(() => alert('机场配置已更新'));
        }
        function renderAircrafts(data) {
            const tbody = document.querySelector('#aircrafts-table tbody');
            tbody.innerHTML = '';
            const mapping = data.aircraft_type_by_tail || {};
            for (const [tail, type] of Object.entries(mapping)) addAircraftRow(tail, type);
        }
        function addAircraftRow(tail='', type='') {
            const tr = document.createElement('tr');
            tr.innerHTML = `<td><input type="text" value="${tail}"></td><td><input type="text" value="${type}"></td><td><button class="btn-del" onclick="this.parentElement.parentElement.remove()">删除</button></td>`;
            document.querySelector('#aircrafts-table tbody').appendChild(tr);
        }
        function saveAircrafts() {
            const mapping = {};
            document.querySelectorAll('#aircrafts-table tbody tr').forEach(tr => {
                const ips = tr.querySelectorAll('input');
                mapping[ips[0].value.toUpperCase()] = ips[1].value.toUpperCase();
            });
            pywebview.api.save_aircrafts({ "aircraft_type_by_tail": mapping }).then(() => alert('机型配置已更新'));
        }
    </script>
</body>
</html>
"""

class Api:
    def check_files(self):
        """检查 input 目录下是否存在带关键字的 xls/xlsx 文件"""
        if not INPUT_DIR.exists():
            return {"flight": False, "fuel": False, "qar": False}
            
        files = list(INPUT_DIR.glob("*.*"))
        names = [f.name for f in files]
        return {
            "flight": any("航班动态" in n for n in names),
            "fuel": any("实际油量" in n for n in names),
            "qar": any("QAR" in n for n in names)
        }

    def upload_file(self, file_type):
        """打开对话框并复制文件到 input 目录，严格保留原后缀名"""
        root = tk.Tk()
        root.withdraw()
        file_path = filedialog.askopenfilename(filetypes=[("Excel files", "*.xls;*.xlsx")])
        root.destroy()

        if not file_path:
            return {"success": False}

        # 核心修复：获取用户上传的源文件的实际后缀名 (如 .xls 或 .xlsx)
        original_ext = Path(file_path).suffix.lower()

        # 生成目标文件名时，保留原始后缀
        target_map = {
            "flight": f"航班动态上传{original_ext}",
            "fuel": f"实际油量上传{original_ext}",
            "qar": f"QAR数据上传{original_ext}"
        }
        
        dest = INPUT_DIR / target_map[file_type]
        INPUT_DIR.mkdir(exist_ok=True)
        shutil.copy(file_path, dest)
        return {"success": True, "filename": dest.name}

    def execute_pipeline(self):
        """核心功能：调用 main.py 中的计算流程"""
        try:
            # 自动寻找文件路径
            def find(k):
                candidates = list(INPUT_DIR.glob(f"*{k}*.xls*"))
                if not candidates: raise Exception(f"找不到含「{k}」的文件")
                return candidates[0]

            stats = run_pipeline(
                flight_file=find("航班动态"),
                fuel_file=find("实际油量"),
                qar_file=find("QAR"),
                output_file=OUTPUT_DIR / OUTPUT_FILE_NAME
            )
            return {"success": True, "output": stats['output_file']}
        except Exception as e:
            return {"success": False, "error": str(e)}

    # JSON 读写部分保持不变
    def load_airports(self):
        p = Path("airports.json")
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else []

    def save_airports(self, data):
        Path("airports.json").write_text(json.dumps(data, ensure_ascii=False, indent=4), encoding="utf-8")
        return True

    def load_aircrafts(self):
        p = Path("aircraft_types.json")
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {"aircraft_type_by_tail": {}}

    def save_aircrafts(self, data):
        Path("aircraft_types.json").write_text(json.dumps(data, indent=2), encoding="utf-8")
        return True

if __name__ == '__main__':
    api = Api()
    webview.create_window('燃油报表工具 - 生产环境版', html=HTML_CONTENT, js_api=api, width=1100, height=800)
    webview.start(gui='edgechromium')