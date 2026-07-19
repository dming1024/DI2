#!/usr/bin/env python3
"""DI-2 CLI entry point — run the drug discovery pipeline."""
from __future__ import annotations

import argparse
import sys
import uuid
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

# Ensure conda env binaries are in PATH (for vina, fpocket, etc.)
import os
_conda_bin = Path(sys.executable).parent
if str(_conda_bin) not in os.environ.get("PATH", ""):
    os.environ["PATH"] = str(_conda_bin) + os.pathsep + os.environ.get("PATH", "")

from core.config import ConfigManager, ConfigError
from core.logging import StructuredLogger
from core.cache import CacheManager
from core.plugin_manager import PluginManager, PluginError
from core.workflow_engine import WorkflowEngine


def main() -> None:
    parser = argparse.ArgumentParser(
        description="DI-2 Discovery Intelligence Pipeline"
    )
    parser.add_argument(
        "--gene", "-g", required=True, help="Gene symbol (e.g., EGFR)"
    )
    parser.add_argument(
        "--disease", "-d", default=None, help="Disease context (e.g., NSCLC)"
    )
    parser.add_argument(
        "--config", "-c", default=None,
        help="Path to config override directory",
    )
    parser.add_argument(
        "--output", "-o",
        default=str(Path(tempfile.gettempdir()) / "di2-output"),
        help="Output directory",
    )
    parser.add_argument(
        "--library", "-l", default=None,
        help="Path to compound library CSV/TSV file (columns: compound_id, smiles). "
             "If not provided, uses built-in 100-compound sample set.",
    )
    parser.add_argument(
        "--plugins", "-p", default="plugins",
        help="Plugin directory path",
    )
    args = parser.parse_args()

    config_dir = Path(args.config) if args.config else Path("configs")
    plugin_dir = Path(args.plugins).resolve()
    output_dir = Path(args.output)
    output_dir.mkdir(parents=True, exist_ok=True)

    # 1. Load configuration
    try:
        cm = ConfigManager()
        config_dict = cm.load(config_dir)
        overrides = {"global": {"work_dir": str(output_dir)}}
        config_dict = cm.merge(config_dict, overrides)
    except ConfigError as e:
        print(f"Configuration error: {e}", file=sys.stderr)
        sys.exit(1)

    # 2. Discover and register plugins
    pm = PluginManager()
    try:
        metas = pm.discover(plugin_dir)
        for meta in metas:
            pm.register(meta.cls)
        print(f"Discovered {len(metas)} plugins in {plugin_dir}")
    except PluginError as e:
        print(f"Plugin error: {e}", file=sys.stderr)
        sys.exit(1)

    # 3. Resolve and freeze config
    config = cm.resolve(config_dict, pm)
    try:
        cm.validate(config)
    except ConfigError as e:
        print(f"Configuration validation failed: {e}", file=sys.stderr)
        sys.exit(1)
    frozen_config = cm.freeze(config)

    # 5. Set up services
    logger = StructuredLogger()
    cache = CacheManager()

    # 6. Build and run engine
    engine = WorkflowEngine(
        plugin_manager=pm,
        config=frozen_config,
        logger=logger,
        cache=cache,
    )

    workflow_id = str(uuid.uuid4())[:8]
    print(f"\nWorkflow {workflow_id}: Gene={args.gene}, Disease={args.disease or 'pan-cancer'}")
    print(f"8 stages: {' → '.join(WorkflowEngine.STAGES)}\n")

    ctx = engine.run(
        workflow_id=workflow_id,
        init_params={
            "gene": args.gene,
            "disease": args.disease,
            "library_file": args.library,
        },
    )

    # 7. Report results
    if ctx.status == "COMPLETED":
        print(f"\nWorkflow {workflow_id} COMPLETED successfully.")
        print(f"Stages completed: {len(ctx.stages)}/8")
        for stage in WorkflowEngine.STAGES:
            result = ctx.stages.get(stage)
            if result:
                status = result.status
                outputs = list(result.outputs.keys())
                print(f"  [{status}] {stage} → {outputs}")
            else:
                print(f"  [SKIPPED] {stage}")
        print(f"\nArtifacts produced: {ctx.artifact_store.list_types()}")
    else:
        print(f"\nWorkflow {workflow_id} FAILED.", file=sys.stderr)
        print(f"Status: {ctx.status}")
        sys.exit(1)


if __name__ == "__main__":
    main()
