from pydantic import Field

from .common import Resource


class Cluster(Resource):
    name: str
    location: str | None = None
class Rack(Resource):
    name: str
    cluster_id: str
class Node(Resource):
    hostname: str
    cluster_id: str
    rack_id: str | None = None
    vendor: str | None = None
    architecture: str | None = None
class CPU(Resource):
    node_id: str
    model: str | None = None
    socket: int | None = Field(default=None, ge=0)
    numa_node: int | None = Field(default=None, ge=0)
class SoftwareInstallation(Resource):
    node_id: str
    name: str
    version: str
