from pydantic import BaseModel
from yaml_reader import read_yaml


class Config(BaseModel):
    environment: str
    stack_name: str
    region: str
    account_id: str


def read_config(path: str = "infra/config/dev.yaml") -> Config:
    """
    Reads the configuration file and returns a Config object.
    :param path:
    :return: Config object
    """
    body = read_yaml(path)
    config = Config(**body)
    return config
