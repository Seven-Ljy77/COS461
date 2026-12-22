# Part 2 of UWCSE's Project 3
#
# based on Lab 4 from UCSC's Networking Class
# which is based on of_tutorial by James McCauley

from pox.core import core
import pox.openflow.libopenflow_01 as of

log = core.getLogger()


class Firewall(object):
    """
    A Firewall object is created for each switch that connects.
    A Connection object for that switch is passed to the __init__ function.
    """

    def __init__(self, connection):
        # Keep track of the connection to the switch so that we can
        # send it messages!
        self.connection = connection    # 定义当前类的 connection 字段

        # 当发生事件时，告知防火墙对象，POX 会自动找 _handle_xxx 开头的函数，并自动调用
        # This binds our PacketIn event listener
        connection.addListeners(self)

        """
        以太网帧
        ├── ARP            dl_type = 0x0806
        ├── IPv6           dl_type = 0x86DD
        └── IPv4           dl_type = 0x0800
            ├── ICMP       nw_proto = 1
            ├── TCP        nw_proto = 6
            └── UDP        nw_proto = 17
        """

        # Flow Mod
        # ARP 包 (ARP 包不是 IPv4)
        fm = of.ofp_flow_mod()
        fm.priority = 3
        fm.match.dl_type = 0x0806   # ARP - dl : Data Link 数据链路层
        fm.actions.append(of.ofp_action_output(port=of.OFPP_FLOOD)) # 执行泛洪
        self.connection.send(fm)    # 将一条防火墙转成字节 TCP 发给交换机
                                    # 在交换机上收到的就是 "加载一条防火墙规则"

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
        print("Unhandled packet :" + str(packet.dump()))


# launch 函数由 POX 调用
def launch():
    """
    Starts the component
    """

    def start_switch(event):
        log.debug("Controlling %s" % (event.connection,))
        Firewall(event.connection)

    # 发生 ConnectionUp 事件时 , 执行 start_switch 函数
    core.openflow.addListenerByName("ConnectionUp", start_switch)
