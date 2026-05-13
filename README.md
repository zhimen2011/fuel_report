# fuel_report

`fuel_report` 是一个航班油量报表项目骨架，用于后续实现以下流程：
- 读取航班动态、实际油量、QAR 三份输入文件
- 合并与计算实际耗油差值
- 按阈值判断是否正常并触发 QAR 查询
- 生成包含 4 个 Sheet 的月度输出报表并进行格式化

## 目录结构

```text
fuel_report/
├── main.py
├── config.py
├── data_loader.py
├── data_merger.py
├── qar_lookup.py
├── calculator.py
├── report_builder.py
├── formatter.py
├── logger.py
├── input/
│   ├── 航班动态列表查询.xls
│   ├── 实际油量.xls
│   └── QAR数据.xlsx
├── output/
├── requirements.txt
└── README.md
```

## 安装依赖

```bash
pip install -r requirements.txt
```

## 运行方式

命令行入口为 `main.py`，支持如下参数：

```bash
python main.py --flight input/航班动态列表查询.xls --fuel input/实际油量.xls --qar input/QAR数据.xlsx --output output/3月.xlsx --threshold 0.15
```

参数说明：
- `--flight`：航班动态文件路径
- `--fuel`：实际油量文件路径
- `--qar`：QAR 数据文件路径
- `--output`：输出报表路径
- `--threshold`：差值阈值（默认 0.15）

## 模块职责

- `main.py`：程序入口，负责参数解析和流程调度
- `config.py`：配置常量定义（阈值、列名映射、默认目录等）
- `data_loader.py`：读取三个 xls/xlsx 输入文件
- `data_merger.py`：航班动态与实际油量关联匹配
- `qar_lookup.py`：当差值超阈值时进行 QAR 数据查询
- `calculator.py`：计算实际耗油、差值、是否正常等字段
- `report_builder.py`：构建 4 个 Sheet 的数据内容
- `formatter.py`：负责 openpyxl 样式、冻结行和自动筛选
- `logger.py`：输出运行统计到控制台和日志文件

## 当前状态

当前仓库仅包含项目框架：
- 已定义模块、函数签名和 docstring
- 所有函数体均为 `pass`
- 未实现任何业务逻辑
