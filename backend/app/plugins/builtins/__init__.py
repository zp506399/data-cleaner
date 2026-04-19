"""
DataScrub 内置插件包
"""
from .trim import TrimPlugin
from .empty_check import EmptyCheckPlugin
from .identity_card import IdentityCardPlugin
from .credit_code import CreditCodePlugin
from .phone_number import PhoneNumberPlugin
from .datetime import DatetimePlugin
from .dict_transform import DictTransformPlugin
from .address import AddressPlugin
from .regex import RegexPlugin
from .certificate_no import CertificateNoPlugin
from .dedup import DedupPlugin

__all__ = [
    "TrimPlugin",
    "EmptyCheckPlugin",
    "IdentityCardPlugin",
    "CreditCodePlugin",
    "PhoneNumberPlugin",
    "DatetimePlugin",
    "DictTransformPlugin",
    "AddressPlugin",
    "RegexPlugin",
    "CertificateNoPlugin",
    "DedupPlugin",
]
