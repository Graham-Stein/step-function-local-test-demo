import os

import yaml


def _yaml_join(loader, node) -> str:
    """
    Handler to join strings
    Usage in yaml files: !join [a,b,c]
    Result abc
    """
    seq = loader.construct_sequence(node)
    return "".join([str(i) for i in seq])


def _yaml_from_env(loader, node) -> str:
    """
    Handler to get strings from environment variables
    Usage in yaml files: !env HOME
    Result "/Users/i40859"
    """
    seq = loader.construct_scalar(node)
    env_var = os.getenv(seq)
    if not env_var:
        raise ValueError(
            f"YAML Reader parse failed. Environment variable {seq} does not exist"
        )
    return env_var


def read_yaml(file_path: str) -> dict:
    """
    Reads a YAML file with a few handlers included.

    Handlers:
        - `!join [a,b,c]` -> returns "abc"
        - `!env [HOME]` -> returns "/Users/i40859"

    :param file_path: Path of yaml file
    :type file_path: ``str``
    """
    with open(file_path, "r") as stream:
        try:
            # Register the handlers
            yaml.add_constructor("!join", _yaml_join)
            yaml.add_constructor("!env", _yaml_from_env)

            yaml_object = yaml.unsafe_load(stream)
            return yaml_object
        except yaml.YAMLError as exc:
            raise ImportError(f"{exc}") from exc
