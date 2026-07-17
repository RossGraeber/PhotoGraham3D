"""Rich terminal progress display for the sample pipeline."""

from rich.console import Console
from rich.progress import BarColumn, Progress, TaskProgressColumn, TextColumn, TimeElapsedColumn

_STAGE_LABELS = {
    "ingest": "Ingesting keyframes",
    "extract": "Extracting mesh",
    "render_before": "Rendering BEFORE",
    "render_after": "Rendering AFTER",
    "encode": "Encoding video",
    "colmap_features": "COLMAP: extracting features",
    "colmap_match": "COLMAP: matching",
    "colmap_map": "COLMAP: mapping (SfM)",
    "colmap_undistort": "COLMAP: undistorting",
    "mvs_interface": "OpenMVS: importing scene",
    "mvs_densify": "OpenMVS: densifying",
    "mvs_mesh": "OpenMVS: meshing",
    "mvs_refine": "OpenMVS: photometric refine",
}


class stage_progress:
    """Context manager yielding a (stage, done, total) callback with live bars."""

    def __enter__(self):
        self._prog = Progress(
            TextColumn("[bold blue]{task.description}"),
            BarColumn(),
            TaskProgressColumn(),
            TimeElapsedColumn(),
            console=Console(),
        )
        self._prog.__enter__()
        tasks = {}

        def on_progress(stage, done, total):
            if stage not in tasks:
                tasks[stage] = self._prog.add_task(
                    _STAGE_LABELS.get(stage, stage), total=total
                )
            self._prog.update(tasks[stage], completed=done, total=total)

        return on_progress

    def __exit__(self, *exc):
        return self._prog.__exit__(*exc)


def run_with_tui(sample_dir, workdir, **kwargs) -> dict:
    """Run the pipeline with live per-stage progress bars. Returns pipeline result."""
    from photograham.pipeline import run_pipeline

    console = Console()
    with Progress(
        TextColumn("[bold blue]{task.description}"),
        BarColumn(),
        TaskProgressColumn(),
        TimeElapsedColumn(),
        console=console,
    ) as prog:
        tasks = {}

        def on_progress(stage, done, total):
            if stage not in tasks:
                tasks[stage] = prog.add_task(_STAGE_LABELS.get(stage, stage), total=total)
            prog.update(tasks[stage], completed=done, total=total)

        result = run_pipeline(sample_dir, workdir, progress=on_progress, **kwargs)

    console.print(
        f"[green]done[/green] kept {result['kept']} frames "
        f"(skipped {result['skipped']}) -> [bold]{result['video']}[/bold]"
    )
    return result
