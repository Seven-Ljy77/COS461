# Part 1 of UWCSE's Mininet-SDN project2
#
# based on Lab Final from UCSC's Networking Class
# which is based on of_tutorial by James McCauley

from pox.core import core
import pox.openflow.libopenflow_01 as of
from pox.lib.addresses import IPAddr, IPAddr6, EthAddr

#TODO:请完成s1_setup，s2_setup，s3_setup，cores21_setup，dcs31_setup的编写
#请注意可能需要引入新的包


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


class Part3Controller(object):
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
        fm.match.nw_src = IPS["hnotrust"]    # 来自 hnotrust1
        self.connection.send(fm)             # 没有动作，即丢弃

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

        fm = of.ofp_flow_mod()
        fm.priority = 2
        fm.match.dl_type = 0x0800
        fm.match.nw_dst = IPS["h20"]                      # 发往 h20
        fm.actions.append(of.ofp_action_output(port=2))   # 从端口 2 发出
        self.connection.send(fm)

        fm = of.ofp_flow_mod()
        fm.priority = 2
        fm.match.dl_type = 0x0800
        fm.match.nw_dst = IPS["h30"]                      # 发往 h30
        fm.actions.append(of.ofp_action_output(port=3))   # 从端口 3 发出
        self.connection.send(fm)

        fm = of.ofp_flow_mod()
        fm.priority = 2
        fm.match.dl_type = 0x0800
        fm.match.nw_dst = IPS["serv1"]                    # 发往 serv1
        fm.actions.append(of.ofp_action_output(port=4))   # 从端口 4 发出
        self.connection.send(fm)

        fm = of.ofp_flow_mod()
        fm.priority = 2
        fm.match.dl_type = 0x0800
        fm.match.nw_dst = IPS["hnotrust"]                 # 发往 hostnotrust
        fm.actions.append(of.ofp_action_output(port=5))   # 从端口 5 发出
        self.connection.send(fm)

        # ARP 泛洪
        fm = of.ofp_flow_mod()
        fm.priority = 1
        fm.match.dl_type = 0x0806
        fm.actions.append(of.ofp_action_output(port=of.OFPP_FLOOD))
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
        print(
            "Unhandled packet from " + str(self.connection.dpid) + ":" + packet.dump()
        )


def launch():
    """
    Starts the component
    """

    def start_switch(event):
        log.debug("Controlling %s" % (event.connection,))
        Part3Controller(event.connection)

    core.openflow.addListenerByName("ConnectionUp", start_switch)
