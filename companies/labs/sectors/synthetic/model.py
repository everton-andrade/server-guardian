"""Small data-only profiles. Values are synthetic; no customer database import."""
from dataclasses import dataclass
import re

from .schema import SECTOR_TABLES
SECTORS=tuple(SECTOR_TABLES)


@dataclass(frozen=True)
class Profile:
    company:str
    sector:str
    records:int=20
    seed:int=42

    def __post_init__(self):
        if not isinstance(self.company,str) or not re.fullmatch(r'[a-z][a-z0-9_-]{0,47}',self.company):raise ValueError('Company must be a short lowercase identifier')
        if self.sector not in SECTORS:raise ValueError('Unknown sector')
        if type(self.records) is not int or not 2<=self.records<=10000:raise ValueError('Use 2 to 10000 records')
        if type(self.seed) is not int or not 0<=self.seed<=2**32-1:raise ValueError('Seed must be an unsigned 32-bit integer')

    @classmethod
    def read(cls,value):
        if not isinstance(value,dict) or set(value)!={'company','sector','records','seed'}:raise ValueError('Only company, sector, records and seed are accepted')
        return cls(**value)
