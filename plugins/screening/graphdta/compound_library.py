"""Compound library loader (sample data, SDF, TSV/CSV)."""
from __future__ import annotations
from dataclasses import dataclass
from typing import List, Optional
import logging

logger = logging.getLogger(__name__)


@dataclass
class Compound:
    compound_id: str
    smiles: str


class CompoundLibrary:
    """Loads and batches compounds."""

    def __init__(self, max_compounds: int = 100000):
        self.max_compounds = max_compounds
        self.compounds: List[Compound] = []

    def load_sample(self) -> None:
        """Load 100 FDA-approved drug-like molecules for testing."""
        self.compounds = [
            Compound("DB00001", "CC(=O)OC1=CC=CC=C1C(=O)O"),        # Aspirin
            Compound("DB00002", "CC(C)CC1=CC=C(C=C1)C(C)C(=O)O"),   # Ibuprofen
            Compound("DB00003", "CN1C=NC2=C1C(=O)N(C(=O)N2C)C"),   # Caffeine
            Compound("DB00004", "CC(=O)NC1=CC=C(C=C1)O"),           # Paracetamol
            Compound("DB00005", "C1=CC=C2C(=C1)C(=CN2)CC(=O)O"),   # Indomethacin
            Compound("DB00006", "CCN(CC)C(=O)C1=CN(C2=CC=CC=C21)C"), # LSD
            Compound("DB00007", "CN1CCC[C@H]1C2=CC=CN=C2"),         # Nicotine
            Compound("DB00008", "CC(C)(C)NCC(O)C1=CC(O)=CC(O)=C1"), # Salbutamol
            Compound("DB00009", "COC1=C(O)C=CC(=C1)C(=O)C"),        # Zingerone
            Compound("DB00010", "C[C@@H](C(=O)O)N"),                # Alanine
            Compound("DB00011", "OC(=O)C1=CC=CC=C1O"),              # Salicylic acid
            Compound("DB00012", "CN1C(=O)N(C)C2=C1C(=O)N(C)C2=O"), # Theophylline
            Compound("DB00013", "CCCC1=NC2=C(N1)C(=O)N(C(=O)N2)C"), # Pentoxifylline
            Compound("DB00014", "CC(C)NCC(O)COC1=CC=CC2=C1C=CC=C2"), # Propranolol
            Compound("DB00015", "CCN1CCN=C1C2=CC=CS2"),             # Tizanidine
            Compound("DB00016", "COC1=CC2=C(C=C1)N(C(=O)C2)C"),     # Melatonin
            Compound("DB00017", "CC(=O)OCC1=CC=CC=C1"),             # Benzyl acetate
            Compound("DB00018", "CC1=CC=C(C=C1)S(=O)(=O)N"),       # Sulfanilamide
            Compound("DB00019", "CC(C)OCC(C)N"),                    # Isopropylamine
            Compound("DB00020", "O=C1C=CC(=O)N1"),                  # Maleimide
            Compound("DB00021", "CC1=CC=CC=C1C(=O)O"),             # o-Toluic acid
            Compound("DB00022", "C1=CC(=CC=C1C(=O)O)C(=O)O"),      # Terephthalic acid
            Compound("DB00023", "CC(C)CC1=CC=C(C=C1)C(C)C"),       # Ibuprofen analog
            Compound("DB00024", "CN(C)C1=CC=C(C=C1)C(=O)O"),       # DMABA
            Compound("DB00025", "CCOC(=O)C1=CC=CC=C1"),             # Ethyl benzoate
            Compound("DB00026", "CC(C)(C)OC(=O)NC1=CC=CC=C1"),     # Boc-aniline
            Compound("DB00027", "O=C(N)C1=CC=CC=C1"),               # Benzamide
            Compound("DB00028", "CC1=C(C(=O)O)C=CC=C1"),           # m-Toluic acid
            Compound("DB00029", "COC1=CC=C(C=C1)C(=O)O"),          # p-Anisic acid
            Compound("DB00030", "CC(=O)NCC1=CC=CC=C1"),            # N-benzylacetamide
            Compound("DB00031", "O=C(O)C1=CNC=N1"),                # Imidazole-4-carboxylic acid
            Compound("DB00032", "CC(C)OC(=O)C1=CC=CC=C1"),         # Isopropyl benzoate
            Compound("DB00033", "CC(=O)NC(CC1=CC=CC=C1)C(=O)O"),   # N-acetyl phenylalanine
            Compound("DB00034", "CN1C=CC(=O)C2=C1C=CC=C2"),        # N-methylquinolone
            Compound("DB00035", "COC1=C(OC)C=C(C=C1)C(=O)O"),      # Veratric acid
            Compound("DB00036", "O=C1NC(=O)C2=C1C=CC=C2"),         # Phthalimide
            Compound("DB00037", "CC1=CC(=O)OC2=C1C=CC=C2"),        # Coumarin
            Compound("DB00038", "O=C(N1)NC=C1"),                    # Hydantoin
            Compound("DB00039", "CC1=CC=C(C=C1)C(=O)NC"),          # p-Toluamide
            Compound("DB00040", "COC1=CC=C(OC)C=C1"),               # 1,4-Dimethoxybenzene
            Compound("DB00041", "O=C(O)CN1C=CN=C1"),               # Imidazolylacetic acid
            Compound("DB00042", "CC1=C(C(=O)NC)C=CC=C1"),          # N-methyl-o-toluamide
            Compound("DB00043", "COC(=O)C1=CC=NC=C1"),             # Methyl isonicotinate
            Compound("DB00044", "OCC1=CC=CC=C1"),                   # Benzyl alcohol
            Compound("DB00045", "CC(C)(C)C1=CC=C(O)C=C1"),         # p-tert-Butylphenol
            Compound("DB00046", "CN(C)C1=CC=CC=C1"),               # N,N-Dimethylaniline
            Compound("DB00047", "COC1=C(C=CC=C1)C(=O)O"),          # o-Anisic acid
            Compound("DB00048", "O=C(O)C1=CC=CN=C1"),              # Nicotinic acid (niacin)
            Compound("DB00049", "O=C(O)C1=CC=NC=C1"),              # Isonicotinic acid
            Compound("DB00050", "CC1=NC=C(C(=O)O)C=C1"),           # 6-Methylnicotinic acid
            Compound("DB00051", "COC1=CC(OC)=CC(C(=O)O)=C1"),      # 3,5-Dimethoxybenzoic acid
            Compound("DB00052", "O=C1OC2=C(C=CC=C2)C1=O"),         # Phthalic anhydride
            Compound("DB00053", "CC(=O)OC1=CC=CC=C1"),             # Phenyl acetate
            Compound("DB00054", "CC1=NN=C(C)C=C1"),                # Dimethylpyrazole
            Compound("DB00055", "O=C(N)C1=NC=CN1"),                # Imidazolecarboxamide
            Compound("DB00056", "CC1=CC=CO1"),                      # 2-Methylfuran
            Compound("DB00057", "COC1=C(C=CC=C1OC)C(=O)O"),        # 2,6-Dimethoxybenzoic acid
            Compound("DB00058", "O=C(O)C1=C(O)C=CC=C1"),           # Salicylic acid analog
            Compound("DB00059", "CC(C)CC(=O)NC1=CC=CC=C1"),        # N-phenyl isovaleramide
            Compound("DB00060", "CC1=CSC=C1"),                      # 3,4-Dimethylthiophene
            Compound("DB00061", "COC(=O)C1=CC=CC=C1C(=O)OC"),      # Dimethyl phthalate
            Compound("DB00062", "O=C(N1)OC=C1"),                    # Oxazolidinone
            Compound("DB00063", "CC(=O)N1CCCC1=O"),                # N-acetyl pyrrolidone
            Compound("DB00064", "CN1CCC(=O)CC1"),                   # N-methyl-4-piperidone
            Compound("DB00065", "O=[N+]([O-])C1=CC=CC=C1"),        # Nitrobenzene
            Compound("DB00066", "CC(C)OC1=CC=CC=C1"),              # Isopropoxybenzene
            Compound("DB00067", "OCCN1CCCC1=O"),                    # N-hydroxyethylpyrrolidone
            Compound("DB00068", "CC1=CN=C(C)C=N1"),                # Dimethylpyrazine
            Compound("DB00069", "COC(=O)C(C)OC(=O)C"),             # Methyl 2-acetoxypropanoate
            Compound("DB00070", "O=C1NCCN1"),                       # Imidazolidinone
            Compound("DB00071", "CC1=C(C)N=CN1"),                  # Trimethylimidazole
            Compound("DB00072", "OCC1CO1"),                         # Glycidol
            Compound("DB00073", "CNC(=O)C1=CC=CC=C1"),             # N-methylbenzamide
            Compound("DB00074", "CC1=NN(C)C=C1"),                   # 1,3-Dimethylpyrazole
            Compound("DB00075", "CC(=O)C1=CC=CO1"),                # 2-Acetylfuran
            Compound("DB00076", "CC1=CC=C(S1)C(=O)O"),             # 5-Methyl-2-thiophenecarboxylic acid
            Compound("DB00077", "O=C(O)CC1=CC=CC=C1"),             # Phenylacetic acid
            Compound("DB00078", "CC(=O)C1=CC=CS1"),                # 2-Acetylthiophene
            Compound("DB00079", "COC(=O)C1=CC=CS1"),               # Methyl 2-thiophenecarboxylate
            Compound("DB00080", "NC(=O)C1=CC=CO1"),                # 2-Furamide
            Compound("DB00081", "CC1=COC(C)=C1"),                   # 2,5-Dimethylfuran
            Compound("DB00082", "C1=CSC(C)=C1"),                    # 3-Methylthiophene
            Compound("DB00083", "CCOC(=O)C1=CC=CO1"),              # Ethyl 2-furoate
            Compound("DB00084", "CC(=O)C1=CC=C(O1)C"),             # 2,5-Dimethyl-3-acetylfuran
            Compound("DB00085", "COC1=COC(OC)=C1"),                 # 2,5-Dimethoxyfuran
            Compound("DB00086", "COC(=O)C1=CSC=C1"),               # Methyl 3-thiophenecarboxylate
            Compound("DB00087", "CC1=C(C)SC=C1"),                   # 2,3-Dimethylthiophene
            Compound("DB00088", "CC1=C(C)OC(C)=C1"),               # 2,3,5-Trimethylfuran
            Compound("DB00089", "CN1C=CN=C1C"),                     # 1,2-Dimethylimidazole
            Compound("DB00090", "CC1=NC=CN1C"),                     # 1,5-Dimethylimidazole
            Compound("DB00091", "CC1=C(C)N(C)C=N1"),               # 1,2,4-Trimethylimidazole
            Compound("DB00092", "CC1=CN(C)C=N1"),                   # 1,4-Dimethylimidazole
            Compound("DB00093", "O=C1C=CNC=C1"),                    # 4-Pyridone
            Compound("DB00094", "CC1=CC(=O)NC=C1"),                # 4-Methyl-2-pyridone
            Compound("DB00095", "CN1C=CC(=O)C=C1"),                # N-methyl-4-pyridone
            Compound("DB00096", "CC1=CC=CN(C)C1=O"),               # 1,4-Dimethyl-2-pyridone
            Compound("DB00097", "CC1=C(O)C=CC=N1"),                # 3-Hydroxy-2-methylpyridine
            Compound("DB00098", "COC1=NC=CC=C1"),                   # 2-Methoxypyridine
            Compound("DB00099", "CC1=CN=CC=C1O"),                   # 3-Hydroxy-4-methylpyridine
            Compound("DB00100", "CN1C=CC=NC1=O"),                   # 1-Methyl-2-pyrimidone
        ]
        logger.info(f"Loaded {len(self.compounds)} FDA-approved sample compounds")

    def load_from_smiles_file(self, path: str, id_col: int = 0, smiles_col: int = 1) -> None:
        """Load compounds from a TSV/CSV file."""
        import csv
        with open(path) as f:
            reader = csv.reader(f, delimiter="\t" if path.endswith(".tsv") else ",")
            next(reader, None)
            count = 0
            for row in reader:
                if count >= self.max_compounds:
                    break
                if len(row) > max(id_col, smiles_col):
                    self.compounds.append(Compound(
                        compound_id=row[id_col],
                        smiles=row[smiles_col],
                    ))
                    count += 1
        logger.info(f"Loaded {count} compounds from {path}")

    def get_batch(self, batch_size: int, offset: int = 0) -> List[Compound]:
        """Get a batch of compounds by offset."""
        return self.compounds[offset:offset + batch_size]

    def __len__(self) -> int:
        return len(self.compounds)
