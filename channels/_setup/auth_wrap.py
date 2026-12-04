"""Run `factverse_engine.py auth` but hand the consent URL to a file instead of the
default browser, so it can be opened in the matching channel's Chrome profile.
usage (cwd = clones repo, FV_CHANNEL set): python auth_wrap.py URLFILE"""
import sys, runpy, webbrowser, pathlib

URLFILE = pathlib.Path(sys.argv[1])


def _to_file(url, *a, **k):
    URLFILE.write_text(url, encoding="utf-8")
    return True


webbrowser.open = _to_file
webbrowser.open_new = _to_file
webbrowser.open_new_tab = _to_file
# the get() controller path used by google_auth_oauthlib
class _B:
    def open(self, url, *a, **k):
        return _to_file(url)
webbrowser.get = lambda *a, **k: _B()

sys.argv = ["factverse_engine.py", "auth"]
sys.path.insert(0, str(pathlib.Path.cwd()))
sys.path.insert(0, str(pathlib.Path.cwd() / "scripts"))
runpy.run_path(str(pathlib.Path.cwd() / "scripts" / "factverse_engine.py"), run_name="__main__")
