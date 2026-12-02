"""WISE-LAB SVG animation engine: deterministic, dependency-free, frame-accurate; LLM (Gemini) as planner."""
from .scene import Project, Scene, PlanError, FORMATS
from .validate import validate_svg, SVGValidationError
from .director import plan_from_narration
from .brain import Brain, GeminiLLM, LLMError, repair_plan, check_plan, SYSTEM
from .catalog import capabilities
from .output import render_frames, write_preview_html, rasterize_available
from .produce import make_video, load_narration

__all__ = ["Project", "Scene", "PlanError", "FORMATS", "validate_svg", "SVGValidationError", "plan_from_narration",
           "Brain", "GeminiLLM", "LLMError", "repair_plan", "check_plan", "SYSTEM", "capabilities",
           "render_frames", "write_preview_html", "rasterize_available", "make_video", "load_narration"]
__version__ = "1.1.0"
