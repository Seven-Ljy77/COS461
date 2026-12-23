# Part 2 of UWCSE's Mininet-SDN project2
#
# based on Lab Final from UCSC's Networking Class
# which is based on of_tutorial by James McCauley

from pox.core import core
import pox.openflow.libopenflow_01 as of
from pox.lib.addresses import IPAddr, IPAddr6, EthAddr

# TODO:请完成s1_setup，s2_setup，s3_setup，cores21_setup，dcs31_setup的编写（与part3相似）
# 自定义函数实现学习型路由器
# 请注意可能需要引入新的包
# 需要对_handle_PacketIn函数进行修改
from pox.lib.packet.ethernet import ethernet
from pox.lib.packet.arp import arp


log = core.getLogger()

# Convenience mappings of hostnames to ips
IPS = {
    "h10": "10.0.1.10",
    "h20": "10.0.2.20",
    "h30": "10.0.3.30",
    "serv1": "10.0.4.10",
    "hnotrust": "172.16.10.100",
}

# Convenience mappings of hostnames to subnets
SUBNETS = {
    "h10": "10.0.1.0/24",
    "h20": "10.0.2.0/24",
    "h30": "10.0.3.0/24",
    "serv1": "10.0.4.0/24",
    "hnotrust": "172.16.10.0/24",
}

# cores21 作为路由器使用的 MAC 地址
ROUTER_MAC = EthAddr("00:00:00:00:00:21")

# 各子网的网关 IP，都由 cores21 扮演
GATEWAYS = ["10.0.1.1", "10.0.2.1", "10.0.3.1", "10.0.4.1", "172.16.10.1"]

class Part4Controller(object):
    """
    A Connection object for that switch is passed to the __init__ function.
    """

    def __init__(self, connection):
        print(connection.dpid)
        # Keep track of the connection to the switch so that we can
        # send it messages!
        self.connection = connection

        # This binds our PacketIn event listener
        connection.addListeners(self)
        # use the dpid to figure out what switch is being created
        if connection.dpid == 1:
            self.s1_setup()
        elif connection.dpid == 2:
            self.s2_setup()
        elif connection.dpid == 3:
            self.s3_setup()
        elif connection.dpid == 21:
            self.cores21_setup()
        elif connection.dpid == 31:
            self.dcs31_setup()
        else:
            print("UNKNOWN SWITCH")
            exit(1)

    # 通用泛洪函数，给 s1 s2 s3 dcs31 用，全部流量泛洪
    def flood(self):
        fm = of.ofp_flow_mod()
        fm.actions.append(of.ofp_action_output(port=of.OFPP_FLOOD))
        self.connection.send(fm)

    def s1_setup(self):
        self.flood()

    def s2_setup(self):
        self.flood()

    def s3_setup(self):
        self.flood()

    def cores21_setup(self):
        # 阻止 hostnotrust 的 ICMP 流量
        fm = of.ofp_flow_mod()
        fm.priority = 3
        fm.match.dl_type = 0x0800            # IPv4
        fm.match.nw_proto = 1                # ICMP
        fm.match.nw_src = SUBNETS["hnotrust"]    # 来自 hnotrust1
        self.connection.send(fm)             # 没有动作，即丢弃

        # 阻止 hostnotrust 的 IP 流量 (向 serv1 的 IP 流量)
        fm = of.ofp_flow_mod()
        fm.priority = 3
        fm.match.dl_type = 0x0800
        fm.match.nw_src = SUBNETS["hnotrust"]
        fm.match.nw_dst = IPS["serv1"]
        self.connection.send(fm)

    def dcs31_setup(self):
        self.flood()

    # used in part 4 to handle individual ARP packets
    # not needed for part 3 (USE RULES!)
    # causes the switch to output packet_in on out_port
    def resend_packet(self, packet_in, out_port):
        msg = of.ofp_packet_out()
        msg.data = packet_in
        action = of.ofp_action_output(port=out_port)
        msg.actions.append(action)
        self.connection.send(msg)

    def _handle_PacketIn(self, event):
        """
        Packets not handled by the router rules will be
        forwarded to this method to be handled by the controller
        """

        packet = event.parsed  # This is the parsed packet data.
        if not packet.parsed:
            log.warning("Ignoring incomplete packet")
            return

        packet_in = event.ofp  # The actual ofp_packet_in message.

        # 如果事件不是 cores21 发起的，或者不是 ARP 包，就不处理直接丢弃
        if self.connection.dpid != 21 or packet.type != ethernet.ARP_TYPE:
            return

        arp_pkt = packet.payload        # 以太网帧里装的 ARP 包
        src_ip = arp_pkt.protosrc       # 发送者的 IP - Protocol Src
        src_mac = arp_pkt.hwsrc         # 发送者的 MAC  - hardware Src
        in_port = event.port            # 从 cores21 的哪个端口进来

        # 将 (发送者的 IP , 发送者的 MAC) 作为一条信息装到路由器上
        # 以后有别的主机要发送给 "这次的发送者" 时 , 路由器就不用问了
        print("学到：", src_ip, src_mac, "端口", in_port)
        fm = of.ofp_flow_mod()
        fm.priority = 2                      # 低于丢弃规则的 3
        fm.match.dl_type = 0x0800
        fm.match.nw_dst = src_ip             # 发往这台主机
        fm.actions.append(of.ofp_action_dl_addr.set_src(ROUTER_MAC))   # 源 MAC 改成路由器
        fm.actions.append(of.ofp_action_dl_addr.set_dst(src_mac))      # 目的 MAC 改成主机
        fm.actions.append(of.ofp_action_output(port=in_port))          # 从学到的端口发出
        self.connection.send(fm)

        # 如果这是一个 ARP 提问，且 ARP 提问的 IP 是 "我"(路由器) 的 IP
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


def launch():
    """
    Starts the component
    """

    def start_switch(event):
        log.debug("Controlling %s" % (event.connection,))
        Part4Controller(event.connection)

    core.openflow.addListenerByName("ConnectionUp", start_switch)
