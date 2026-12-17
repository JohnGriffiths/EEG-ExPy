"""The ERP CORE experiments.

Ports of the six tasks of the ERP CORE (Kappenman, Farrens, Zhang, Stewart &
Luck, 2021, NeuroImage 225, 117465; https://erpinfo.org/erp-core), which
between them elicit seven ERP components. See README.md in this folder.
"""

from typing import TYPE_CHECKING

from eegnb.utils.missing import missing_class

from . import analysis, designs, published, reference, stimuli
from .reference import ERP_CORE_REFERENCE

if TYPE_CHECKING:
    from .flankers import ERPCoreFlankers
    from .mmn import ERPCoreMMN
    from .n170 import ERPCoreN170
    from .n2pc import ERPCoreN2pc
    from .n400 import ERPCoreN400
    from .p3 import ERPCoreP3
else:
    try:
        from .flankers import ERPCoreFlankers
        from .mmn import ERPCoreMMN
        from .n170 import ERPCoreN170
        from .n2pc import ERPCoreN2pc
        from .n400 import ERPCoreN400
        from .p3 import ERPCoreP3
    except ImportError:
        _Missing = missing_class("PsychoPy", "Stimulus presentation experiments", "stimpres")
        ERPCoreFlankers = ERPCoreMMN = ERPCoreN170 = _Missing
        ERPCoreN2pc = ERPCoreN400 = ERPCoreP3 = _Missing

# Name of each experiment in the command line interface and in data folders.
ERP_CORE_EXPERIMENTS = {
    "erpcore-N170": ERPCoreN170,
    "erpcore-MMN": ERPCoreMMN,
    "erpcore-N2pc": ERPCoreN2pc,
    "erpcore-N400": ERPCoreN400,
    "erpcore-P3": ERPCoreP3,
    "erpcore-flankers": ERPCoreFlankers,
}
