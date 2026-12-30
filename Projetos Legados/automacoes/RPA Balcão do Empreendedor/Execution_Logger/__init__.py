"""Local execution diagnostics. Never records credentials or request bodies."""
import json
import re
import traceback
from datetime import datetime
from pathlib import Path
from functools import wraps
from inspect import signature
from time import monotonic
from urllib.parse import urlsplit

# Structural snapshot: preserve tags and useful selectors, not page text or values.
DOM_SCRIPT = """root => {
    const copy = root.cloneNode(true);
    for (const node of [copy, ...copy.querySelectorAll('*')]) {
        if (['SCRIPT','STYLE','IFRAME','OBJECT','EMBED'].includes(node.tagName)) {
            node.remove(); continue;
        }
        for (const attr of [...node.attributes]) {
            if (!['id','class','type','role','hidden','disabled','aria-hidden','style'].includes(attr.name))
                node.removeAttribute(attr.name);
            else if (attr.name === 'style') {
                const display = node.style.display, visibility = node.style.visibility;
                node.removeAttribute('style');
                if (display) node.style.display = display;
                if (visibility) node.style.visibility = visibility;
            }
        }
        for (const child of [...node.childNodes]) {
            if (child.nodeType === 3 && child.textContent.trim()) child.textContent = '[texto omitido]';
            if (child.nodeType === 8) child.remove();
        }
    }
    return copy.outerHTML;
}"""

def safe_error_message(error):
    """Extract diagnostic facts without exposing locator previews or form values."""
    raw = str(error)
    lower = raw.lower()
    api = re.match(r"^([A-Za-z_][A-Za-z0-9_.]*):", raw)
    prefix = api.group(1) + ": " if api else ""
    if "strict mode violation" in lower:
        count = re.search(r"resolved to (\d+) elements?", lower)
        return prefix + "strict mode violation" + (
            f": locator resolved to {count.group(1)} elements" if count else ""
        )
    timeout = re.search(r"timeout\s+(\d+(?:\.\d+)?)\s*ms", lower)
    if timeout:
        return prefix + f"Timeout {timeout.group(1)}ms exceeded"
    for phrase in (
        "target page, context or browser has been closed",
        "execution context was destroyed",
        "element is not attached to the dom",
        "element is not visible",
        "element is not enabled",
        "intercepts pointer events",
        "net::err_aborted",
        "net::err_connection_reset",
        "net::err_connection_timed_out",
        "net::err_name_not_resolved",
    ):
        if phrase in lower:
            return prefix + phrase
    return prefix + type(error).__name__ + " (mensagem original omitida por segurança)"


class ExecutionLogger:
    def __init__(self, root):
        self.path = Path(root)
        self.context = {}
        self.last_operation = {}
        self.errors = 0
        self.last_exception = None
        self.enabled = True
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_text("", encoding="utf-8")
        except OSError:
            self.enabled = False

    def write(self, content):
        if not self.enabled:
            return
        try:
            with self.path.open("a", encoding="utf-8") as file:
                file.write(content)
        except OSError:
            pass

    def event(self, level, message, **details):
        stamp = datetime.now().isoformat(timespec="milliseconds")
        context = {**self.context, **details}
        suffix = " | " + json.dumps(context, ensure_ascii=False, default=str) if context else ""
        self.write(f"[{stamp}] {level} | {message}{suffix}\n")

    def attach(self, page):
        page.on("console", lambda msg: self.event("BROWSER", "Console event", console_type=msg.type) if msg.type in ("error", "warning") else None)
        page.on("pageerror", lambda err: self.event("BROWSER", "JavaScript exception", error_type=type(err).__name__))
        page.on("requestfailed", lambda req: self.event("NETWORK", "Request failed", method=req.method, resource=req.resource_type))
        page.on("response", lambda res: self.event("NETWORK", "HTTP error", status=res.status, method=res.request.method, resource=res.request.resource_type) if res.status >= 400 else None)

    def capture(self, error, page=None):
        if error is self.last_exception:
            return
        self.last_exception = error
        self.errors += 1
        message = safe_error_message(error)
        self.event("ERROR", type(error).__name__, operation=self.last_operation, error_message=message)
        if not self.enabled:
            return
        self.write(f"\n{'=' * 70}\nERRO {self.errors:03d}\n{'=' * 70}\n")
        # Preserve diagnostic facts, not raw exception previews or source lines.
        frames = traceback.extract_tb(error.__traceback__)
        self.write("TRACEBACK:\n" + "\n".join(f"{Path(f.filename).name}:{f.lineno} in {f.name}" for f in frames) + "\n" + type(error).__name__ + "\n")
        self.write("\nMENSAGEM DA EXCEÇÃO:\n" + message + "\n")
        info = dict(self.context, operation=self.last_operation, error_type=type(error).__name__, error_message=message)
        if page is not None:
            try:
                url = urlsplit(page.url)
                info["origin"] = f"{url.scheme}://{url.hostname}"
                self.write("\nDOM HTML:\n" + page.evaluate("() => (" + DOM_SCRIPT + ")(document.documentElement)") + "\n")
                selector = self.last_operation.get("selector")
                if selector:
                    locator = page.locator(("xpath=" if self.last_operation.get("selector_type") == "xpath" else "") + selector)
                    info["element_count"] = locator.count()
                    if info["element_count"]:
                        info["element_visible"] = locator.first.is_visible()
                        self.write("\nELEMENTO HTML:\n" + locator.first.evaluate(DOM_SCRIPT, timeout=2000) + "\n")
                info["visible_modals"] = page.locator("div.modalAlert:visible").count()
            except Exception as diagnostic_error:
                info["capture_error"] = type(diagnostic_error).__name__
        self.write("\nCONTEXTO:\n" + json.dumps(info, ensure_ascii=False, indent=2, default=str) + "\n" + "=" * 70 + "\n\n")

def tracked(method):
    @wraps(method)
    def wrapper(self, *args, **kwargs):
        logger = getattr(self, "diagnostics", None)
        if logger is None:
            return method(self, *args, **kwargs)
        bound = signature(method).bind(self, *args, **kwargs)
        bound.apply_defaults()
        details = {"operation": method.__name__}
        for key in ("selector", "element", "selector_type", "state", "check", "timeout"):
            value = bound.arguments.get(key)
            if value is not None:
                details["selector" if key == "element" else key] = value
        logger.last_operation = details
        start = monotonic()
        logger.event("DEBUG", "Operation started", **details)
        try:
            result = method(self, *args, **kwargs)
        except Exception as error:
            try:
                logger.capture(error, self.page)
            except Exception:
                pass
            raise
        logger.event("DEBUG", "Operation finished", elapsed_ms=round((monotonic()-start)*1000), result=result if isinstance(result, bool) else None, **details)
        return result
    return wrapper
