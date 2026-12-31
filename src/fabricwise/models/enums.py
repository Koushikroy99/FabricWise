from enum import Enum


class EvidenceType(str, Enum):
    DECLARED = "declared"
    OBSERVED = "observed"
    TESTED = "tested"
class ResultStatus(str, Enum):
    PASS = "PASS"
    FAIL = "FAIL"
    WARNING = "WARNING"
    UNKNOWN = "UNKNOWN"
class FabricTechnology(str, Enum):
    ETHERNET = "ethernet"
    INFINIBAND = "infiniband"
class ConnectionType(str, Enum):
    NVLINK = "nvlink"
    PCIE = "pcie"
    NUMA_AFFINITY = "numa_affinity"
    NVSWITCH = "nvswitch"
