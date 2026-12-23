# 华东师范大学数据科学与工程学院实验报告

- 课程名称：计算机网络
- 年级：大二
- 指导教师：赵明昊
- 姓名：刘嘉逸
- 学号：10254602402

## 一、实验任务

本次实验为 Mininet 大作业，主题为软件定义网络（SDN）。使用 Mininet 搭建虚拟网络，使用 POX 编写控制器，通过 OpenFlow 协议向 Open vSwitch 交换机下发流表规则。

| 部分 | 任务 | 修改的文件 |
|---|---|---|
| Part 1 | 用 Python 编写一台交换机连接四台主机的拓扑 | `project1/topos/part1.py` |
| Part 2 | 实现简单防火墙，只允许 ARP 和 ICMP 通过 | `project1/pox/a1part2controller.py` |
| Part 3 | 配置五台交换机，核心交换机按目的 IP 指定端口转发，并限制外部主机 | `project2/pox/a2part1controller.py` |
| Part 4 | 将核心交换机改为学习型路由器，处理 ARP 并动态安装转发规则 | `project2/pox/a2part2controller.py` |

## 二、使用环境

| 用途 | 环境或工具 |
|---|---|
| 宿主系统与提交仓库 | Windows 11，`D:\programming\COS461-Public` |
| 虚拟机 | Vagrant 2.4.9、VirtualBox 7.0.26，`ubuntu/focal64`（Ubuntu 20.04） |
| 虚拟机项目目录 | `/home/vagrant/project-1`、`/home/vagrant/project-2` |
| 网络模拟 | Mininet 2.3.0 |
| 虚拟交换机 | Open vSwitch 2.13.8 |
| 控制器 | POX 0.7.0（gar） |
| Python | Python 3.8.10 |
| 代码编辑 | VS Code，通过 Remote-SSH 连接虚拟机 |

## 三、实验过程

### 1. 配置实验环境

按照要求将 `包`、`project1`、`project2` 放到 `mininet-environment` 目录下，执行 `vagrant up --provider=virtualbox` 创建虚拟机。

登录虚拟机后执行 `sudo PYTHON=python3 mininet/util/install.sh -a` 安装，再运行 `sudo mn --test pingall`，结果为 0% 丢包，`ovs-vsctl show` 和 `pox.py --help` 也输出正常。

实验命令运行的是 `/home/vagrant/project-1` 中的文件，而共享目录中的文件位于 `/vagrant/project1`，两者默认是独立的副本。为避免每次修改后手动复制，我将前者改为指向后者的软链接：

```bash
ln -s /vagrant/project1 ~/project-1
ln -s /vagrant/project2 ~/project-2
```

POX 按模块名在 `~/pox/pox/misc` 中查找控制器，因此还需要将控制器文件链接到该目录。该目录由 root 所有，先用 `chown` 修改归属，再创建链接。

### 2. Part 1：编写网络拓扑

在 `build()` 中添加一台交换机和四台主机，并将每台主机连接到交换机：

```python
def build(self):
    s1 = self.addSwitch("s1")
    h1 = self.addHost("h1")
    h2 = self.addHost("h2")
    h3 = self.addHost("h3")
    h4 = self.addHost("h4")
    self.addLink("h1" , "s1")
    self.addLink("h2" , "s1")
    self.addLink("h3" , "s1")
    self.addLink("h4" , "s1")
```

`addSwitch`、`addHost`、`addLink` 继承自 Mininet 的 `Topo` 类。这里没有指定控制器，Mininet 使用自带的默认控制器，因此不编写规则也能互通。

运行 `sudo python3 ~/project-1/topos/part1.py`，结果如下。

![Part 1 的 pingall、iperf 和 dump 输出](images/part1_mininet.png)

| 命令 | 结果 | 说明 |
|---|---|---|
| `pingall` | 0% dropped（12/12） | 四台主机两两互通 |
| `iperf h1 h4` | 21.2 / 21.3 Gbits/sec | h1 与 h4 之间可以建立 TCP 连接 |
| `dump` | 四台主机、s1 和控制器 c0 | 主机 IP 为 10.0.0.1 至 10.0.0.4，s1 的四个端口对应四条链路 |

链路没有设置带宽上限，iperf 的数值主要反映虚拟机自身的处理能力，不代表真实网线的速度。

### 3. Part 2：实现防火墙

s1 连接控制器后，POX 触发 `ConnectionUp` 事件，创建 `Firewall` 对象。我在 `__init__` 中一次性下发三条规则，之后由交换机查流表处理数据包，不需要控制器逐个处理。

| 优先级 | 匹配条件 | 动作 |
|---:|---|---|
| 3 | ARP（`dl_type = 0x0806`） | 泛洪 |
| 2 | IPv4 且为 ICMP（`dl_type = 0x0800`，`nw_proto = 1`） | 泛洪 |
| 1 | 其他 IPv4（`dl_type = 0x0800`） | 丢弃 |

```python
# ICMP 且 IPv4
fm = of.ofp_flow_mod()
fm.priority = 2
fm.match.dl_type = 0x0800   # IPv4
fm.match.nw_proto = 1       # ICMP
fm.actions.append(of.ofp_action_output(port=of.OFPP_FLOOD)) # 执行泛洪
self.connection.send(fm)

# 丢弃其他 IPv4 流量（不添加 action 即为丢弃）
fm = of.ofp_flow_mod()
fm.priority = 1
fm.match.dl_type = 0x0800   # IPv4
self.connection.send(fm)
```

`ofp_flow_mod` 表示一条修改流表的消息，`match` 为匹配条件，`actions` 为动作，动作列表为空时丢弃数据包。ICMP 包同时符合后两条规则，所以放行规则的优先级必须高于丢弃规则。

初稿中三条规则共用了同一个 `fm` 对象，前一条的匹配条件和动作会保留到后一条，导致最后一条仍然是 ICMP 泛洪，而不是丢弃 IPv4。改为每条规则重新创建 `ofp_flow_mod` 后解决。

先启动控制器，再启动 Mininet：

```bash
sudo ~/pox/pox.py misc.a1part2controller
sudo python3 ~/project-1/topos/part2.py
```

控制器输出中的 `connected` 表示 s1 已连接。之后的 `Unhandled packet` 为主机自动发送的 IPv6 包，没有匹配任何规则，因此被送到控制器，不影响实验。

![Part 2 控制器输出](images/part2_controller.png)

![Part 2 的 pingall、iperf 和流表](images/part2_mininet.png)

| 命令 | 结果 | 说明 |
|---|---|---|
| `pingall` | 66% dropped（4/12） | 只有同一子网的 h1 与 h4、h2 与 h3 互通 |
| `iperf h1 h4` | 挂起，手动中断 | TCP 流量被丢弃，无法建立连接 |
| `dpctl dump-flows` | 三条规则 | 与代码中的规则一致 |

执行 iperf 后，丢弃规则的 `n_packets` 为 5。pingall 只产生 ARP 和 ICMP 流量，不会命中该规则，说明 iperf 的 TCP 包由防火墙规则丢弃。跨子网的主机无法 ping 通，是因为主机没有配置网关，不知道如何将数据包发往其他子网。

### 4. Part 3：多交换机网络

本部分有五台交换机，控制器根据 `dpid` 区分交换机并调用对应的 `setup` 函数。

**次级交换机。** s1、s2、s3 和 dcs31 只负责传递流量，使用同一个泛洪函数。规则没有设置匹配条件，因此匹配所有数据包：

```python
def flood(self):
    fm = of.ofp_flow_mod()
    fm.actions.append(of.ofp_action_output(port=of.OFPP_FLOOD))
    self.connection.send(fm)
```

**核心交换机。** cores21 需要为 IP 流量指定端口。Mininet 按 `addLink` 的顺序从 1 开始为交换机端口编号，由此得到端口 1 至 5 分别通向 s1、s2、s3、dcs31 和 hnotrust1。规则如下：

| 优先级 | 匹配条件 | 动作 |
|---:|---|---|
| 3 | 来自 hnotrust1 的 ICMP | 丢弃 |
| 3 | 来自 hnotrust1、发往 serv1 的 IPv4 | 丢弃 |
| 2 | 发往 h10、h20、h30、serv1、hnotrust1 的 IPv4 | 分别从端口 1、2、3、4、5 发出 |
| 1 | ARP | 泛洪 |

```python
# 阻止 hostnotrust 的 IP 流量 (向 serv1 的 IP 流量)
fm = of.ofp_flow_mod()
fm.priority = 3
fm.match.dl_type = 0x0800
fm.match.nw_src = IPS["hnotrust"]
fm.match.nw_dst = IPS["serv1"]
self.connection.send(fm)

# 为 IP 流量指定端口
fm = of.ofp_flow_mod()
fm.priority = 2
fm.match.dl_type = 0x0800
fm.match.nw_dst = IPS["h10"]                      # 发往 h10
fm.actions.append(of.ofp_action_output(port=1))   # 从端口 1 发出
self.connection.send(fm)
```

丢弃规则的优先级高于转发规则，否则 hnotrust1 的数据包会先被转发。发往 hnotrust1 的转发规则也不能省略，因为 TCP 通信是双向的，常规主机的回复需要能够返回 hnotrust1。

编写时，我将函数调用写成了 `self.flood(self)`，运行时报错 `TypeError: flood() takes 1 positional argument but 2 were given`。通过对象调用方法时，Python 会自动传入 `self`，改为 `self.flood()` 后正常。

![Part 3 控制器输出](images/part3_controller.png)

![Part 3 的 pingall、iperf 和流表](images/part3_mininet.png)

| 命令 | 结果 | 说明 |
|---|---|---|
| `pingall` | 40% dropped（12/20） | 除 hnotrust1 外，其余主机全部互通 |
| `iperf hnotrust1 h10` | 24.2 / 24.3 Gbits/sec | hnotrust1 可以与常规主机进行非 ICMP 通信 |
| `iperf h10 serv1` | 21.8 / 21.9 Gbits/sec | 常规主机可以访问服务器 |
| `dpctl dump-flows` | cores21 八条，其余交换机各一条 | 与代码中的规则一致 |

h10 等主机 ping hnotrust1 时，请求可以送达，但 hnotrust1 返回的 ICMP 回复会被丢弃，因此同样显示不通。

截图中“hnotrust1 发往 serv1”的丢弃规则计数为 0，因为 pingall 产生的 ICMP 已经由另一条同优先级规则处理。这条规则另外用 TCP 连接测试过，hnotrust1 无法连接 serv1，测试过程没有包含在截图中。

### 5. Part 4：学习型路由器

本部分不再预先填写主机的 ARP 表，主机的默认路由也改为各自子网的网关，例如 h10 的网关为 `10.0.1.1`。主机访问其他子网前，需要先通过 ARP 查询网关的 MAC 地址，而拓扑中没有实际的网关设备，因此由 cores21 扮演网关并回复。

次级交换机仍使用泛洪规则。cores21 启动时只安装两条丢弃规则，源地址改为匹配 hnotrust1 所在子网，不安装任何静态转发规则。另外定义路由器自身的 MAC 地址和网关 IP：

```python
# cores21 作为路由器使用的 MAC 地址
ROUTER_MAC = EthAddr("00:00:00:00:00:21")

# 各子网的网关 IP，都由 cores21 扮演
GATEWAYS = ["10.0.1.1", "10.0.2.1", "10.0.3.1", "10.0.4.1", "172.16.10.1"]
```

这两项是路由器自身的配置，主机的 MAC 地址和所在端口没有写入代码，全部在运行时学习。

由于 cores21 没有 ARP 规则，ARP 包会被送到控制器，触发 `_handle_PacketIn`。处理过程分为三步。

**第一步，学习发送者的位置。** 从 ARP 包中取得发送者的 IP 和 MAC，并从事件中取得进入 cores21 的端口：

```python
arp_pkt = packet.payload        # 以太网帧里装的 ARP 包
src_ip = arp_pkt.protosrc       # 发送者的 IP
src_mac = arp_pkt.hwsrc         # 发送者的 MAC
in_port = event.port            # 从 cores21 的哪个端口进来
```

**第二步，安装转发规则。** 之后发往该主机的 IPv4 包由交换机直接转发，不再经过控制器：

```python
fm = of.ofp_flow_mod()
fm.priority = 2                      # 低于丢弃规则的 3
fm.match.dl_type = 0x0800
fm.match.nw_dst = src_ip             # 发往这台主机
fm.actions.append(of.ofp_action_dl_addr.set_src(ROUTER_MAC))   # 源 MAC 改成路由器
fm.actions.append(of.ofp_action_dl_addr.set_dst(src_mac))      # 目的 MAC 改成主机
fm.actions.append(of.ofp_action_output(port=in_port))          # 从学到的端口发出
self.connection.send(fm)
```

跨子网的数据包到达 cores21 时，目的 MAC 是路由器的地址，转发前需要改为目标主机的 MAC，否则目标主机不会接收。动作按顺序执行，因此修改 MAC 必须放在输出之前。

**第三步，回复网关查询。** 如果收到的是 ARP 请求，且查询的是网关 IP，则构造 ARP 回复并从原端口发回：

```python
if arp_pkt.opcode == arp.REQUEST and str(arp_pkt.protodst) in GATEWAYS:
    reply = arp()
    reply.opcode = arp.REPLY
    reply.hwsrc = ROUTER_MAC                # 答案：网关的 MAC
    reply.protosrc = arp_pkt.protodst       # 被问的网关 IP
    reply.hwdst = src_mac                   # 回给提问者
    reply.protodst = src_ip                 # 回答给这个 IP

    eth = ethernet(type=ethernet.ARP_TYPE, src=ROUTER_MAC, dst=src_mac)
    eth.payload = reply                         # 把 ARP 装进以太网帧
    self.resend_packet(eth.pack(), in_port)     # 从原端口发回去
```

`ofp_flow_mod` 安装的规则会保留在流表中，而 `resend_packet` 使用的 `ofp_packet_out` 只发送一个数据包。对于尚未学到目的地的 IPv4 包，控制器直接返回，不进行转发，即丢弃。

控制器输出显示，五台主机的 IP、MAC 和端口均由 ARP 学到。同一主机多次发送 ARP 时会重复学习，新规则覆盖旧规则。

![Part 4 控制器输出](images/part4_controller.png)

![Part 4 的两次 pingall、iperf 和流表](images/part4_mininet.png)

| 命令 | 结果 | 说明 |
|---|---|---|
| 第一次 `pingall` | 70% dropped（6/20） | 路由器仍在学习 |
| 第二次 `pingall` | 40% dropped（12/20） | 学习完成，除 hnotrust1 外全部互通 |
| `iperf hnotrust1 h10` | 20.4 / 20.4 Gbits/sec | 非 ICMP 流量可以通信 |
| `iperf h10 serv1` | 17.4 / 17.4 Gbits/sec | 常规主机可以访问服务器 |
| `dpctl dump-flows` | cores21 有两条丢弃规则和五条学到的转发规则 | 转发规则包含 MAC 改写和输出端口 |

**为什么路由器获知路由之前，某些 ping 会失败？** 路由器只有收到某台主机发出的 ARP，才能知道该主机的位置。第一次 pingall 从 h10 开始，此时 h20 等主机还没有发送过 ARP，cores21 没有对应的转发规则，数据包被丢弃，所以 h10 全部失败。随后 h20 ping h10 时，h10 已经被学到，h20 也因发送 ARP 而被学到，所以能够成功。所有主机都发送过 ARP 后，第二次 pingall 便只剩与 hnotrust1 有关的失败。

与 Part 3 相同，截图中没有触发“hnotrust1 子网发往 serv1”的丢弃规则。另外使用 TCP 测试时，hnotrust1 无法连接 serv1。

### 6. 结果汇总

| 检查项 | 结果 |
|---|---|
| Part 1 四台主机互通 | 通过 |
| Part 2 允许 ARP、ICMP，丢弃其他 IPv4 流量 | 通过 |
| Part 3 cores21 按指定端口转发 IP 流量 | 通过 |
| Part 3、4 阻止 hnotrust1 发送 ICMP | 通过 |
| Part 3、4 阻止 hnotrust1 访问 serv1 | 通过，TCP 测试未截图 |
| Part 3、4 hnotrust1 与 h10 进行 TCP 通信 | 通过 |
| Part 4 动态学习并回复网关 ARP | 通过 |

本次实验中，我在 AI 的讲解和代码示例帮助下分阶段完成代码，自行运行实验并截图。AI 还协助排查环境问题、检查代码、在虚拟机中复测，并整理了本报告初稿。

## 四、总结

本次实验完成了 Mininet 拓扑编写、简单防火墙、多交换机静态转发和学习型路由器四个部分，运行结果符合作业要求。

通过实验，我理解了 SDN 中控制平面与数据平面的分工：控制器决定规则，交换机按照流表处理数据包，双方通过 OpenFlow 通信。能够提前确定的规则应在交换机连接时下发，只有需要动态获取的信息才交给 `_handle_PacketIn` 处理。

从 Part 3 到 Part 4，我也进一步理解了二层地址与三层地址的关系。数据包跨子网传输时，源 IP 和目的 IP 保持不变，MAC 地址则在经过路由器时改写，而 ARP 负责建立 IP 与 MAC 之间的对应关系。此外，规则优先级、每条规则使用独立的消息对象，以及结合流表计数判断规则是否生效，都是编写和调试控制器时需要注意的地方。
