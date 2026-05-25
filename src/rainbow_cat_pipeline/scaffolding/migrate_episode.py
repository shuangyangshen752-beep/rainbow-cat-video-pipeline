"""Migrate an existing episode's hardcoded config into episode_config.yaml.

Parses generate_storyboard.py for BG_LIGHT, CINEMATIC, style descriptors,
and build_video.py for motion_presets and sfx_assignments.
Outputs episode_config.yaml in the episode directory.
Does NOT modify the original .py files.

Usage:
  rainbow-cat-migrate --episode "D:\\...\\第9期_AI虚拟恋人"
"""

import argparse
import ast
import os
import re
import sys
import textwrap

import yaml


def _parse_dict_from_source(source: str, dict_name: str) -> dict:
    """Extract a dict literal by name from Python source."""
    tree = ast.parse(source)
    for node in ast.iter_child_nodes(tree):
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id == dict_name:
                    return _eval_ast_node(node.value)
    return {}


def _parse_str_from_source(source: str, var_name: str) -> str:
    """Extract a string variable by name from Python source."""
    tree = ast.parse(source)
    for node in ast.iter_child_nodes(tree):
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id == var_name:
                    return _eval_ast_node(node.value)
    return ""


def _eval_ast_node(node):
    """Evaluate a simple AST node to a Python value."""
    if isinstance(node, ast.Constant):
        return node.value
    elif isinstance(node, ast.Dict):
        result = {}
        for k, v in zip(node.keys, node.values):
            key = _eval_ast_node(k)
            result[key] = _eval_ast_node(v)
        return result
    elif isinstance(node, ast.List):
        return [_eval_ast_node(e) for e in node.elts]
    elif isinstance(node, ast.Tuple):
        return tuple(_eval_ast_node(e) for e in node.elts)
    elif isinstance(node, ast.Name):
        return node.id
    elif isinstance(node, ast.BinOp):
        return f"({_eval_ast_node(node.left)} {_op_str(node.op)} {_eval_ast_node(node.right)})"
    elif isinstance(node, ast.Call):
        args = ", ".join(_eval_ast_node(a) for a in node.args)
        func = _eval_ast_node(node.func) if isinstance(node.func, ast.Name) else "?"
        return f"{func}({args})"
    elif isinstance(node, ast.JoinedStr):
        parts = []
        for v in node.values:
            if isinstance(v, ast.Constant):
                parts.append(v.value)
            elif isinstance(v, ast.FormattedValue):
                parts.append(f"{{{_eval_ast_node(v.value)}}}")
        return "".join(parts)
    elif isinstance(node, ast.UnaryOp):
        op = "-" if isinstance(node.op, ast.USub) else "+"
        return f"{op}{_eval_ast_node(node.operand)}"
    return str(node) if node else ""


def _op_str(op):
    return {ast.Add: "+", ast.Sub: "-", ast.Mult: "*", ast.Div: "/"}.get(type(op), "?")


def _extract_motion_presets(source: str) -> dict:
    """Extract motion_preset() if/elif branches from build_video.py.

    Returns {scene_id: {z_expr, x_expr, y_expr, desc}} dict.
    Each expression has 'n_frames' replaced by 'N' for the template placeholder.
    """
    tree = ast.parse(source)
    func_node = None
    for node in ast.iter_child_nodes(tree):
        if isinstance(node, ast.FunctionDef) and node.name == "motion_preset":
            func_node = node
            break
    if func_node is None:
        return {}

    # Get source lines for the function
    lines = source.splitlines()
    func_lines = lines[func_node.lineno - 1:func_node.end_lineno]

    presets = {}
    current_sid = None

    for node in ast.walk(func_node):
        if isinstance(node, ast.If):
            test = ast.unparse(node.test) if hasattr(ast, "unparse") else _unparse_expr(node.test)
            m = re.match(r"sid\s*==\s*(\d+)", test)
            if m:
                current_sid = int(m.group(1))
                # Extract the body expressions
                body_source = _get_body_source(node.body, lines)
                z_expr, x_expr, y_expr, desc = _parse_motion_body(body_source)
                if z_expr:
                    presets[current_sid] = {
                        "z_expr": z_expr.replace("n_frames", "N"),
                        "x_expr": x_expr.replace("n_frames", "N"),
                        "y_expr": y_expr.replace("n_frames", "N"),
                        "desc": desc,
                    }

    return presets


def _unparse_expr(node):
    """Simple unparse for expressions (fallback when ast.unparse unavailable)."""
    if isinstance(node, ast.Compare):
        left = _unparse_expr(node.left)
        ops = []
        for op, comp in zip(node.ops, node.comparators):
            op_str = {ast.Eq: "==", ast.NotEq: "!=", ast.Lt: "<",
                      ast.Gt: ">", ast.LtE: "<=", ast.GtE: ">="}.get(type(op), "?")
            ops.append(f"{op_str} {_unparse_expr(comp)}")
        return f"{left} {' '.join(ops)}"
    elif isinstance(node, ast.Name):
        return node.id
    elif isinstance(node, ast.Constant):
        return repr(node.value)
    return str(node)


def _get_body_source(body_nodes, lines):
    """Reconstruct source for a list of AST statements."""
    if not body_nodes:
        return ""
    first = body_nodes[0].lineno - 1
    last = body_nodes[-1].end_lineno
    return "\n".join(lines[first:last])


def _parse_motion_body(body_source: str):
    """Parse z/x/y/desc assignments from a motion preset branch body.

    Resolves f-string variables (step, z0, etc.) by extracting local assignments
    from the branch body and inlining them.
    """
    # First pass: collect local variable assignments
    local_vars = {}
    for line in body_source.splitlines():
        line = line.strip()
        m = re.match(r"(\w+)\s*=\s*(.+)$", line)
        if m:
            name = m.group(1)
            if name in ("z", "x", "y", "desc"):
                continue
            expr_text = m.group(2).strip()
            # Replace n_frames -> N for template compatibility
            expr_text = expr_text.replace("n_frames", "N")
            # Keep only simple expressions that can be inlined into ffmpeg zoompan
            local_vars[name] = expr_text

    z_expr, x_expr, y_expr, desc = "", "", "", ""
    for line in body_source.splitlines():
        line = line.strip()
        if line.startswith("z = f") or line.startswith("z=f"):
            z_expr = _extract_fstring_expr(line, local_vars)
        elif line.startswith("z = ") or line.startswith("z="):
            z_expr = _extract_plain_str(line)
        elif line.startswith("x = f") or line.startswith("x=f"):
            x_expr = _extract_fstring_expr(line, local_vars)
        elif line.startswith("x = ") or line.startswith("x="):
            x_expr = _extract_plain_str(line)
        elif line.startswith("y = f") or line.startswith("y=f"):
            y_expr = _extract_fstring_expr(line, local_vars)
        elif line.startswith("y = ") or line.startswith("y="):
            y_expr = _extract_plain_str(line)
        elif "desc" in line and "=" in line:
            m = re.search(r"""['"](.+?)['"]""", line)
            if m:
                desc = m.group(1)
    return z_expr, x_expr, y_expr, desc


def _extract_fstring_expr(line: str, local_vars: dict) -> str:
    """Extract an f-string and expand {var} placeholders from local_vars.

    Input:  z = f"min(zoom+{step:.6f},1.06)"
    Output: "min(zoom+0.06/max(N,1),1.06)"  (after expanding step)
    """
    m = re.search(r"""f['"](.+)['"]\s*$""", line)
    if not m:
        return ""
    template = m.group(1)

    def _replace(match):
        ref = match.group(1)
        var_name = ref.split(":")[0]
        if var_name in local_vars:
            return local_vars[var_name]
        # Handle numeric literals like {0.1:.1f} -> 0.1
        try:
            return str(float(var_name))
        except ValueError:
            pass
        return ref  # keep as-is if unresolved

    return re.sub(r"\{([^}]+)\}", _replace, template)


def _extract_plain_str(line: str) -> str:
    """Extract a plain (non-f) string value from an assignment."""
    m = re.search(r"""['"](.+)['"]\s*$""", line)
    if m:
        return m.group(1)
    return ""


def _extract_sfx_assignments(source: str) -> list:
    """Extract sfx_assignments list from build_video.py.

    Returns list of {name, scene_offset_index, time_offset, volume} dicts.
    Handles formats:
      - Tuple list: [("name", offsets[i] - i*T + delta, vol), ...]
      - Dict list:  [{"name": ..., "scene_offset_index": ..., ...}]
    """
    tree = ast.parse(source)
    sfx_list = None
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id in ("sfx_assignments", "SFX_ASSIGNMENTS"):
                    sfx_list = node.value
                    break

    if sfx_list is None or not isinstance(sfx_list, ast.List):
        return []

    # Try dict format first (new format)
    result = []
    for elt in sfx_list.elts:
        if isinstance(elt, ast.Dict):
            d = {}
            for k, v in zip(elt.keys, elt.values):
                d[_eval_ast_node(k)] = _eval_ast_node(v)
            if "name" in d:
                result.append(d)
            continue

        if not isinstance(elt, ast.Tuple):
            continue

        name = _eval_ast_node(elt.elts[0])
        start_expr_node = elt.elts[1]
        vol = float(_eval_ast_node(elt.elts[2]))

        # Parse start_time expression: offsets[i] - i * T + delta
        # Use ast.unparse (Python 3.9+) or source segment
        try:
            start_src = ast.unparse(start_expr_node)
        except AttributeError:
            start_src = _unparse_expr(start_expr_node)

        # Match pattern: offsets[N] - N * T + delta
        # Handle variations: offsets[1]-1*T+0.3, offsets[1] - 1 * T + 0.3, etc.
        pattern = r"offsets\s*\[\s*(\d+)\s*\]\s*-\s*\1\s*\*\s*T\s*\+\s*([\d.]+)"
        m = re.search(pattern, start_src.replace(" ", ""))
        if m:
            result.append({
                "name": name,
                "scene_offset_index": int(m.group(1)),
                "time_offset": float(m.group(2)),
                "volume": vol,
            })
        else:
            # Fallback: try to extract offsets index and constant offset
            idx_m = re.search(r"offsets\s*\[\s*(\d+)\s*\]", start_src)
            offset_m = re.search(r"([\d.]+)\s*$", start_src)
            if idx_m and offset_m:
                result.append({
                    "name": name,
                    "scene_offset_index": int(idx_m.group(1)),
                    "time_offset": float(offset_m.group(1)),
                    "volume": vol,
                })

    return result


def migrate_episode(episode_dir: str) -> str:
    """Run migration on a single episode directory.

    Returns path to the created episode_config.yaml.
    """
    episode_dir = os.path.abspath(episode_dir)
    storyboard_py = os.path.join(episode_dir, "generate_storyboard.py")
    build_py = os.path.join(episode_dir, "build_video.py")

    if not os.path.exists(storyboard_py):
        print(f"ERROR: generate_storyboard.py not found in {episode_dir}")
        sys.exit(1)
    if not os.path.exists(build_py):
        print(f"ERROR: build_video.py not found in {episode_dir}")
        sys.exit(1)

    with open(storyboard_py, "r", encoding="utf-8") as f:
        sb_source = f.read()
    with open(build_py, "r", encoding="utf-8") as f:
        bv_source = f.read()

    # Extract from storyboard
    style_3d = _parse_str_from_source(sb_source, "STYLE_3D")
    char_human = _parse_str_from_source(sb_source, "CHAR_HUMAN")
    char_cat = _parse_str_from_source(sb_source, "CHAR_CAT")
    bg_light = _parse_dict_from_source(sb_source, "BG_LIGHT")
    cinematic = _parse_dict_from_source(sb_source, "CINEMATIC")

    # Extract from build_video
    motion_presets = _extract_motion_presets(bv_source)
    sfx_assignments = _extract_sfx_assignments(bv_source)

    # Build YAML
    config = {
        "style_3d": style_3d or "Pixar-style 3D CGI animation...",
        "char_human": char_human or "Rainbow-haired girl...",
        "char_cat": char_cat or "Tiny fluffy rainbow-colored cat...",
        "bg_light": bg_light,
        "cinematic": cinematic,
        "motion_presets": motion_presets,
        "sfx_assignments": sfx_assignments,
    }

    out_path = os.path.join(episode_dir, "episode_config.yaml")
    with open(out_path, "w", encoding="utf-8") as f:
        yaml.dump(config, f, allow_unicode=True, default_flow_style=False, sort_keys=False,
                  width=120)

    print(f"  Extracted {len(bg_light)} bg_light entries")
    print(f"  Extracted {len(cinematic)} cinematic entries")
    print(f"  Extracted {len(motion_presets)} motion presets")
    print(f"  Extracted {len(sfx_assignments)} SFX assignments")
    print(f"  -> {out_path}")

    return out_path


def main():
    parser = argparse.ArgumentParser(
        description="Migrate existing episode to episode_config.yaml")
    parser.add_argument("--episode", required=True,
                        help="Path to episode directory")
    args = parser.parse_args()
    migrate_episode(args.episode)


if __name__ == "__main__":
    main()
