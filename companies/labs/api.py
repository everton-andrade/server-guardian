"""Labs v1 port; no VM starts as an import side effect."""
from pathlib import Path
import importlib.util
from holding.layout import ROOT
CONTRACT='sg.company.labs.v1'


def laboratory(manifest):
    spec=importlib.util.spec_from_file_location('_guardian_labs_manage',ROOT/'lab/manage.py')
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    return module.Lab(Path(manifest))


def replica_plan(profile,**approvals):
    from .sectors.replicas.builder import plan
    return plan(profile,**approvals)


def prepare_replica(profile,base,base_sha256,output,**options):
    from .sectors.replicas.builder import prepare
    return prepare(profile,base,base_sha256,output,**options)


def synthetic_data(profile):
    from .sectors.synthetic.generate import generate
    return generate(profile)


def validate_synthetic_data(data):
    from .sectors.synthetic.validate import validate
    return validate(data)


def prepare_scenario(profile,source,directory):
    from .sectors.scenario.service import prepare
    return prepare(profile,source,directory)
