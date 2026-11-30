# 华东师范大学数据科学与工程学院实验报告

- 课程名称：计算机网络
- 年级：大二
- 指导教师：赵明昊
- 姓名：刘嘉逸
- 学号：10254602402

## 一、实验任务

本次实验为 Assignment 5，主题为网络安全与端口扫描检测。使用给定的 NetFlow 数据分析访问普林斯顿大学网络的流量，并实现简化的 Bro 在线端口扫描检测算法。

Part A 计算全部 TCP 流中含 SYN、但不含 ACK 的流量比例，识别可能与扫描有关的连接尝试。Part B 结合指定高危端口进行分类，比较不同端口类别中的 SYN-only 比例，再按源 IP 区分潜在恶意、正常及兼具两类行为的主机，并查询两个潜在恶意 IP 的 WHOIS 信息。Part C 根据每个源主机访问的不同目的 IP 数量判断是否拦截，并绘制阈值变化对拦截主机数量的影响曲线。

## 二、使用环境

| 用途 | 环境或工具 |
|---|---|
| 宿主系统 | Windows |
| Windows 仓库 | `D:\programming\COS461-Public` |
| 实际代码编辑与运行 | WSL Ubuntu 22.04.5 LTS |
| 编辑器 | Windows VS Code，通过 WSL 扩展连接 Ubuntu，使用 Python、Jupyter 扩展 |
| 作业目录 | `/home/liujiayi/programming/COS461/assignments/assignment5/ass5-python3` |
| Python | Python 3.10.12 |
| 虚拟环境 | 作业目录中的 `.venv` |
| Notebook 执行 | VS Code 内选择 `.venv/bin/python` 作为内核 |
| 主要依赖 | ipykernel、matplotlib；csv、collections 等使用 Python 标准库 |
| 数据及辅助文件 | `netflow.csv`、`testing.py`、`plotting.py` |

老师允许使用 Python 2 或 Python 3。课程推荐在 Vagrant 的 Python 2 环境中启动 Jupyter，再通过 Windows 浏览器编辑；本次选择在 WSL 中使用 Python 3，通过 VS Code 直接编辑和执行 Notebook，后续再通过 github 将代码同步至 windows 端和 vagrant 端

## 三、实验过程

### 1. 配置虚拟环境与 Notebook 内核

开始时，我请 AI 帮助检查 WSL 和 VS Code 环境，确认 Ubuntu 和 Python 3.10 可以使用，但最初缺少 Notebook 内核及绘图库。随后在 `ass5-python3` 下创建并激活 `.venv`，安装所需依赖。终端检查结果如下：

```text
which python
/home/liujiayi/programming/COS461/assignments/assignment5/ass5-python3/.venv/bin/python

python --version
Python 3.10.12
```

在 VS Code 中首次运行单元格时，界面提示安装或启用 Python、Jupyter 扩展。完成扩展配置后，发现 Notebook 选中的是全局 `/usr/bin/python3`，于是通过内核选择器改为虚拟环境中的 Python。终端激活虚拟环境并不等于 Notebook 自动使用同一解释器，需要单独确认内核。

配置后，单元格一度持续转圈，即使只保留 `print("hahah")` 也没有输出。AI 读取日志确认虚拟环境依赖可导入，内核曾成功启动，之后出现调试及中断记录。最后我重启 Notebook 内核，单元格恢复运行。

### 2. 读取 NetFlow 数据并理解字段

使用 `csv.DictReader` 将 `netflow.csv` 读为字典列表 `netflow_data`，并使用 `pprint` 查看第一条记录。实际读取结果为 105360 条。

数据包含起止日期、起止时间、持续时间、协议、源和目的 IP、源和目的端口、包数、字节数、TCP 标志以及路由器输入输出接口等 16 个字段。每行是流的汇总记录，不是单个数据包。CSV 字段值读入后是字符串，需要数值比较时再转换。

样例记录的 `Packets` 为 1、`Duration (s)` 为 0，起止日期和时间相同。我起初怀疑这一现象，经过讨论理解到：只有一个包时，首次和末次观察就是同一次事件，因此这种记录正常。

### 3. Part A：统计 SYN-only TCP 流

我先确认题目要求的分母是全部 TCP 流，而不是全部协议的流量。筛选条件为：

```python
x["Protocol"] == "TCP" and "S" in x["Flags"] and "A" not in x["Flags"]
```

这里 SYN-only 表示包含 S 且不包含 A，并不要求 Flags 只能有 S。SYN-only 是扫描线索，正常连接失败也可能出现这种特征，不能只凭单条记录断定攻击。

我使用 `filter`、`list` 和 `len` 统计数量。初稿计算的是 0 到 1 的比例，经检查后补上乘以 100，保存为变量并传给检查函数。

| 统计项 | 实际结果 |
|---|---:|
| SYN-only TCP 流占全部 TCP 流 | 88.43306936620677% |
| `check_synonly_percent` | Hashes match |

### 4. Part B：按端口与源主机分类

按照题目要求，将 `135`、`139`、`445`、`1433` 作为指定高危端口，按“是否发往高危端口”和“是否 SYN-only”划分 TCP 流。

这一阶段初稿使用了不存在的 `Port` 字段，随后修正为 `Dst port`。两个条件百分比最初也错误地使用全部 TCP 流作为分母，后来分别改为高危端口 TCP 流和其他端口 TCP 流。另有一处 `filter` 漏传数据列表、三行输出重复打印同一变量的问题，一并修正。

| 统计项 | 实际结果 |
|---|---:|
| 高危端口流占全部 TCP 流 | 5.895719378452663% |
| 高危端口 TCP 流中的 SYN-only 比例 | 99.79229171474728% |
| 其他端口 TCP 流中的 SYN-only 比例 | 87.72140368126546% |

三个百分比均通过对应 hash 检查。指定高危端口流中的 SYN-only 比例更高，但其他端口中也存在大量 SYN-only 流。

接下来按源 IP 建立集合，只考虑源 IP 不属于 `128.112.*.*` 的 TCP 流：发送过 SYN-only 或高危端口流量的主机进入潜在恶意集合；发送过非 SYN-only 且目的端口不在高危列表中流量的主机进入正常集合。将两个集合的交集作为 questionable，并从前两个集合中去掉交集。

实现时，我曾把 `Dst port` 写成 `Dst Port`，引发字段错误；后续虽然字段名修正，但遗漏 TCP 协议筛选，导致主机数量检查不通过。补上协议条件后，使用集合交集和差集完成分类：

```python
questionable_hosts_set = malicious_hosts_set & benign_hosts_set
malicious_hosts_set -= questionable_hosts_set
benign_hosts_set -= questionable_hosts_set
```

| 分类 | 主机数量 |
|---|---:|
| benign，去除交集后 | 66 |
| malicious，去除交集后 | 4479 |
| questionable，两个集合的交集 | 12 |

三项主机数量均通过 hash 检查。这里的分类依据是本题规则，不代表已确认这些主机实施了攻击。

### 5. 查询两个潜在恶意 IP

我从去除交集后的潜在恶意主机集合中选取 `218.109.1.132` 和 `119.160.215.10`，通过 WHOIS 页面查询并将结果记录到 Notebook。

| IP | 已记录的 WHOIS 信息摘要 |
|---|---|
| `218.109.1.132` | 属于 `218.109.1.0–218.109.1.255`；网络名称 `WASU-BB`；国家代码 CN；联系人登记地址位于浙江杭州 |
| `119.160.215.10` | 属于 `119.160.215.0–119.160.215.255`；网络名称 `ULP-PK`；描述为 `ULTRA LINK (PRIVATE) LIMITED`；国家代码 PK |

以上是所查询登记记录的摘要。WHOIS 反映地址资源登记信息，不能证明实际攻击者身份，联系人地址也不等于设备所在地。此外，实验流量采集于 2015 年，当前登记信息不一定代表当时归属。本阶段完成了两份 WHOIS 记录，Notebook 尚未补充独立网上搜索的发现和来源。

### 6. Part C：实现简化的 Bro 检测算法

这一部分我先通过提问理解算法：对已知正常服务，只追踪失败连接；对其他服务，追踪所有连接。失败连接沿用含 S、无 A 的判断。为每个源 IP 统计被追踪连接涉及的不同目的 IP 数量，严格超过阈值 T 后拦截。

起初我不理解 `self.tracked` 的统计从何而来，后来确认它是 `defaultdict(set)`：字典按源 IP 索引，每个值是目的 IP 集合，由 `process_flow()` 逐条更新。集合使用 `.add()` 自动去重，无需手动检查目的 IP 是否重复，也无需为新源 IP 手动初始化集合。

我完成的两个方法如下：

```python
def block_connection(self, host_ip):
    return len(self.tracked[host_ip]) > self.T

def process_flow(self, netflow_record):
    if int(netflow_record["Dst port"]) not in self.good_services:
        self.tracked[netflow_record["Src IP addr"]].add(netflow_record["Dst IP addr"])
    elif "S" in netflow_record["Flags"] and "A" not in netflow_record["Flags"]:
        self.tracked[netflow_record["Src IP addr"]].add(netflow_record["Dst IP addr"])
```

`good_services` 为 `[80, 22, 23, 25, 113, 20, 70]`。由于它保存整数而 CSV 保存字符串，因此先用 `int()` 转换目的端口。

阈值为 100 时，实际得到 112 个被拦截主机，与题目提示的“约 115”略有差别。

### 7. 绘制阈值敏感性曲线

第一次生成列表时，我直接追加 `run_bro(i)` 返回的集合，绘图报错 `TypeError: unhashable type: 'set'`。随后改为追加 `len(run_bro(i))`，使每个列表元素表示被拦截主机数量。

最初循环写成 `range(1, 121)`，虽然有 120 个元素，但与绘图函数从 0 开始的横轴错位。经检查后改为题目要求的 `range(120)`：

```python
blocked_host_num = []
for i in range(120):
    blocked_host_num.append(len(run_bro(i)))
plot_bro(blocked_host_num)
```

下图从最新 Notebook 已保存的 PNG 输出直接导出。

![Bro 算法阈值与拦截主机数量曲线](images/bro_threshold.png)

| 阈值 T | 拦截主机数量 |
|---|---:|
| 0 | 1745 |
| 1 | 608 |
| 100 | 112 |
| 119 | 109 |

阈值提高时，拦截主机数量不会增加。较低阈值可以更早拦截，但更容易将正常行为误判；较高阈值要求积累更多不同目的 IP 的证据，可能减少误报，但会延迟拦截并漏掉较小规模的扫描。

### 8. 结果复核与当前完成范围

| 检查项 | 结果 |
|---|---|
| 读取数据 | 105360 条 |
| Part A 检查 | 1 项 hash 通过 |
| Part B 百分比检查 | 3 项 hash 通过 |
| Part B 主机数量检查 | 3 项 hash 通过 |
| 已有全部代码单元顺序执行 | 通过 |
| 阈值列表 | 120 项，对应 0–119 |
| `T = 100` | 112 台 |
| 绘图调用 | 成功 |

本次实验中，代码由我分阶段编写，AI 提供概念解释、错误定位、代码建议和独立复核，并协助整理本报告。

## 四、总结

本次实验完成了 NetFlow 数据读取、SYN-only 比例统计、高危端口分类、外部源主机集合分析、两个 IP 的 WHOIS 查询，以及简化 Bro 算法和阈值曲线。七个课程 hash 检查全部通过，阈值 100 的实际拦截结果为 112 台。

通过逐步编写和排错，我理解了网络流与数据包的区别、TCP 标志在扫描分析中的作用，以及可疑流量和恶意主机之间不能简单画等号。实现中练习了 `filter`、`map`、集合交并差及 `defaultdict(set)`，也认识到百分比的分母、字典键大小写、字符串与整数类型，以及绘图横轴与数据索引都需要逐项核对。
