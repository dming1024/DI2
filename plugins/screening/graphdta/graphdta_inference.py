"""GraphDTA dual-tower binding affinity prediction.

Replicates the GraphDTA (GINConvNet) inference pipeline:
  1. SMILES → molecular graph (RDKit atom features + edge index)
  2. Protein sequence → categorical encoding (1D-CNN tower)
  3. Drug graph → GINConv tower
  4. Concatenate → FC layers → predicted binding affinity
"""
from __future__ import annotations
import logging
import time
from pathlib import Path
from typing import List, Optional
import numpy as np
from rdkit import Chem
import networkx as nx

logger = logging.getLogger(__name__)

# ── Constants (matching GraphDTA/create_data.py) ──────────────────────────
_SEQ_VOCAB = "ABCDEFGHIKLMNOPQRSTUVWXYZ"
_SEQ_DICT = {v: i + 1 for i, v in enumerate(_SEQ_VOCAB)}
_MAX_SEQ_LEN = 1000


# ── SMILES → molecular graph (from GraphDTA/create_data.py) ──────────────

def _one_of_k_encoding(x, allowable_set):
    if x not in allowable_set:
        raise ValueError(f"input {x} not in allowable set: {allowable_set}")
    return [x == s for s in allowable_set]


def _one_of_k_encoding_unk(x, allowable_set):
    """Maps inputs not in the allowable set to the last element."""
    if x not in allowable_set:
        x = allowable_set[-1]
    return [x == s for s in allowable_set]


def _atom_features(atom) -> np.ndarray:
    """78-dim atom features (matching GraphDTA atom_features)."""
    return np.array(
        _one_of_k_encoding_unk(
            atom.GetSymbol(),
            [
                "C", "N", "O", "S", "F", "Si", "P", "Cl", "Br", "Mg",
                "Na", "Ca", "Fe", "As", "Al", "I", "B", "V", "K", "Tl",
                "Yb", "Sb", "Sn", "Ag", "Pd", "Co", "Se", "Ti", "Zn", "H",
                "Li", "Ge", "Cu", "Au", "Ni", "Cd", "In", "Mn", "Zr",
                "Cr", "Pt", "Hg", "Pb", "Unknown",
            ],
        )
        + _one_of_k_encoding(atom.GetDegree(), list(range(11)))
        + _one_of_k_encoding_unk(atom.GetTotalNumHs(), list(range(11)))
        + _one_of_k_encoding_unk(
            atom.GetValence(Chem.ValenceType.IMPLICIT),  # type: ignore[arg-type]
            list(range(11)),
        )
        + [atom.GetIsAromatic()]
    )


def _smile_to_graph(smile: str):
    """Convert SMILES to molecular graph (atom features + edge index).

    Returns (num_atoms, features, edge_index).
    Matching GraphDTA/create_data.py smile_to_graph.
    """
    mol = Chem.MolFromSmiles(smile)
    if mol is None:
        raise ValueError(f"RDKit could not parse SMILES: {smile}")

    c_size = mol.GetNumAtoms()

    features = []
    for atom in mol.GetAtoms():
        feature = _atom_features(atom)
        features.append(feature / sum(feature))

    edges = []
    for bond in mol.GetBonds():
        edges.append([bond.GetBeginAtomIdx(), bond.GetEndAtomIdx()])
    g = nx.Graph(edges).to_directed()
    edge_index = [[e1, e2] for e1, e2 in g.edges]

    return c_size, features, edge_index


# ── Protein sequence encoding ────────────────────────────────────────────

def _seq_to_categorical(sequence: str) -> np.ndarray:
    """Encode protein sequence as categorical integers (1-26).

    Matching GraphDTA/create_data.py seq_cat.
    """
    x = np.zeros(_MAX_SEQ_LEN, dtype=np.int64)
    for i, ch in enumerate(sequence[:_MAX_SEQ_LEN]):
        x[i] = _SEQ_DICT.get(ch, 0)
    return x


# ── GINConvNet model (from GraphDTA/models/ginconv.py) ──────────────────

import torch
from torch.nn import Sequential
from torch_geometric.nn import GINConv, global_add_pool
from torch_geometric import data as gdata


class GINConvNet(torch.nn.Module):
    """GINConvNet: GINConv for drug graph + 1D-CNN for protein sequence."""

    def __init__(
        self,
        n_output: int = 1,
        num_features_xd: int = 78,
        num_features_xt: int = 25,
        n_filters: int = 32,
        embed_dim: int = 128,
        output_dim: int = 128,
        dropout: float = 0.2,
    ):
        super().__init__()

        dim = 32
        self.dropout = torch.nn.Dropout(dropout)
        self.relu = torch.nn.ReLU()
        self.n_output = n_output

        # Drug GNN tower
        nn1 = Sequential(torch.nn.Linear(num_features_xd, dim), torch.nn.ReLU(), torch.nn.Linear(dim, dim))
        self.conv1 = GINConv(nn1)
        self.bn1 = torch.nn.BatchNorm1d(dim)

        nn2 = Sequential(torch.nn.Linear(dim, dim), torch.nn.ReLU(), torch.nn.Linear(dim, dim))
        self.conv2 = GINConv(nn2)
        self.bn2 = torch.nn.BatchNorm1d(dim)

        nn3 = Sequential(torch.nn.Linear(dim, dim), torch.nn.ReLU(), torch.nn.Linear(dim, dim))
        self.conv3 = GINConv(nn3)
        self.bn3 = torch.nn.BatchNorm1d(dim)

        nn4 = Sequential(torch.nn.Linear(dim, dim), torch.nn.ReLU(), torch.nn.Linear(dim, dim))
        self.conv4 = GINConv(nn4)
        self.bn4 = torch.nn.BatchNorm1d(dim)

        nn5 = Sequential(torch.nn.Linear(dim, dim), torch.nn.ReLU(), torch.nn.Linear(dim, dim))
        self.conv5 = GINConv(nn5)
        self.bn5 = torch.nn.BatchNorm1d(dim)

        self.fc1_xd = torch.nn.Linear(dim, output_dim)

        # Protein 1D-CNN tower
        self.embedding_xt = torch.nn.Embedding(num_features_xt + 1, embed_dim)
        self.conv_xt_1 = torch.nn.Conv1d(
            in_channels=1000, out_channels=n_filters, kernel_size=8
        )
        self.fc1_xt = torch.nn.Linear(32 * 121, output_dim)

        # Combined layers
        self.fc1 = torch.nn.Linear(256, 1024)
        self.fc2 = torch.nn.Linear(1024, 256)
        self.out = torch.nn.Linear(256, self.n_output)

    def forward(self, data):
        x, edge_index, batch = data.x, data.edge_index, data.batch
        target = data.target

        # Drug GNN
        x = torch.nn.functional.relu(self.conv1(x, edge_index))
        x = self.bn1(x)
        x = torch.nn.functional.relu(self.conv2(x, edge_index))
        x = self.bn2(x)
        x = torch.nn.functional.relu(self.conv3(x, edge_index))
        x = self.bn3(x)
        x = torch.nn.functional.relu(self.conv4(x, edge_index))
        x = self.bn4(x)
        x = torch.nn.functional.relu(self.conv5(x, edge_index))
        x = self.bn5(x)
        x = global_add_pool(x, batch)
        x = torch.nn.functional.relu(self.fc1_xd(x))
        x = torch.nn.functional.dropout(x, p=0.2, training=self.training)

        # Protein 1D-CNN
        embedded_xt = self.embedding_xt(target)
        conv_xt = self.conv_xt_1(embedded_xt)
        xt = conv_xt.view(-1, 32 * 121)
        xt = self.fc1_xt(xt)

        # Concat
        xc = torch.cat((x, xt), 1)
        xc = self.fc1(xc)
        xc = self.relu(xc)
        xc = self.dropout(xc)
        xc = self.fc2(xc)
        xc = self.relu(xc)
        xc = self.dropout(xc)
        out = self.out(xc)
        return out


# ── Public API ────────────────────────────────────────────────────────────

def run_graphdta_screening(
    protein_sequence: str,
    library: "CompoundLibrary",
    config: "ScreeningConfig",
) -> "ScreeningResult":
    """Run GraphDTA dual-tower binding affinity screening.

    1. Encode protein sequence once (categorical → 1D-CNN → 128-dim)
    2. For each compound: SMILES → molecular graph → GNN → 128-dim
    3. Concatenate → FC → affinity prediction
    4. Rank by predicted affinity (higher = stronger binding)
    """
    from .compound_library import CompoundLibrary
    from core.contracts import ScreeningResult, ScoredCompound, ScreeningConfig

    t0 = time.monotonic()

    device = _resolve_device(getattr(config, "device", "auto"))
    model_path = _resolve_model_path(getattr(config, "model_weights", None))

    logger.info(f"Loading GraphDTA model from {model_path}")
    model = _load_model(model_path, device)

    # Pre-encode protein sequence
    protein_cat = _seq_to_categorical(protein_sequence)
    protein_tensor = torch.LongTensor([protein_cat]).to(device)

    # Pre-compute protein features (same for all compounds)
    with torch.no_grad():
        embedded_xt = model.embedding_xt(protein_tensor)
        conv_xt = model.conv_xt_1(embedded_xt)
        protein_feat = conv_xt.view(-1, 32 * 121)
        protein_feat = model.fc1_xt(protein_feat)  # (1, 128)

    # Screen each compound
    ranked: List[ScoredCompound] = []
    for compound in library.compounds:
        try:
            c_size, features, edge_index = _smile_to_graph(compound.smiles)
        except ValueError:
            logger.warning(f"Skipping {compound.compound_id}: invalid SMILES")
            continue

        # Build PyG Data object
        data = gdata.Data(
            x=torch.Tensor(features).to(device),
            edge_index=torch.LongTensor(edge_index).transpose(1, 0).to(device),
            target=protein_tensor,
        )
        data.__setitem__("c_size", torch.LongTensor([c_size]).to(device))
        data.batch = torch.zeros(c_size, dtype=torch.long).to(device)
        data.y = torch.FloatTensor([0.0]).to(device)  # dummy

        with torch.no_grad():
            # Drug GNN
            x = model.relu(model.conv1(data.x, data.edge_index))
            x = model.bn1(x)
            x = model.relu(model.conv2(x, data.edge_index))
            x = model.bn2(x)
            x = model.relu(model.conv3(x, data.edge_index))
            x = model.bn3(x)
            x = model.relu(model.conv4(x, data.edge_index))
            x = model.bn4(x)
            x = model.relu(model.conv5(x, data.edge_index))
            x = model.bn5(x)
            x = global_add_pool(x, data.batch)
            x = model.relu(model.fc1_xd(x))
            x = model.dropout(x)  # drug_feat (1, 128)

            # Concat drug + protein
            xc = torch.cat((x, protein_feat), 1)  # (1, 256)
            xc = model.fc1(xc)
            xc = model.relu(xc)
            xc = model.dropout(xc)
            xc = model.fc2(xc)
            xc = model.relu(xc)
            xc = model.dropout(xc)
            affinity = model.out(xc).item()

        ranked.append(ScoredCompound(
            compound_id=compound.compound_id,
            smiles=compound.smiles,
            ai_score=float(affinity),
        ))

    # Sort by affinity: higher = stronger binding (the model was trained on
    # -log10(Kd/1e9) for Davis, so higher values = better binding)
    ranked.sort(key=lambda c: c.ai_score, reverse=True)
    top_n = getattr(config, "top_n", 500)
    ranked = ranked[:top_n]

    elapsed = time.monotonic() - t0
    logger.info(
        f"GraphDTA screening: {len(ranked)} compounds in {elapsed:.1f}s, "
        f"top affinity: {ranked[0].ai_score:.4f}"
    )

    return ScreeningResult(
        ranked_compounds=ranked,
        protein_embedding=None,
        elapsed_seconds=elapsed,
    )


# ── Helpers ───────────────────────────────────────────────────────────────

def _resolve_device(device: str) -> str:
    if device == "auto":
        return "cuda" if torch.cuda.is_available() else "cpu"
    return device


def _resolve_model_path(config_path: Optional[str]) -> Path:
    if config_path:
        p = Path(config_path)
        if p.is_file():
            return p
    # Default: look in ../GraphDTA relative to DI2
    default = Path(__file__).resolve().parent.parent.parent.parent.parent / "GraphDTA" / "model_GINConvNet_davis.model"
    if default.is_file():
        return default
    raise FileNotFoundError(
        f"GraphDTA model weights not found. "
        f"Tried config path: {config_path}, default: {default}"
    )


def _load_model(model_path: Path, device: str) -> GINConvNet:
    model = GINConvNet().to(device)
    state_dict = torch.load(model_path, map_location=device, weights_only=True)
    model.load_state_dict(state_dict)
    model.eval()
    return model
