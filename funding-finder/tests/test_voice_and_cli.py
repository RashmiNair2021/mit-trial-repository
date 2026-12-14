from types import SimpleNamespace

from funding_finder import cli, voice


class FakeWhisper:
    """Stands in for faster-whisper: Hindi speech, translated to English."""

    def transcribe(self, audio, task, **opts):
        info = SimpleNamespace(language="hi", language_probability=0.97)
        text = {"translate": "I need a grant for my AI startup in Pune",
                "transcribe": "मुझे पुणे में अपने एआई स्टार्टअप के लिए अनुदान चाहिए"}[task]
        return iter([SimpleNamespace(text=" " + text)]), info


def test_transcribe_returns_original_and_english(monkeypatch):
    monkeypatch.setattr(voice, "_model", lambda *a: FakeWhisper())
    t = voice.transcribe("request.wav")
    assert t.language == "hi"
    assert t.english == "I need a grant for my AI startup in Pune"
    assert t.original.startswith("मुझे")


def test_cli_audio_to_report(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(voice, "_model", lambda *a: FakeWhisper())
    profile = tmp_path / "p.yaml"
    profile.write_text("applicant_types: []\ncountry: india\nsectors: [ai]\n")
    code = cli.main(["--audio", "x.wav", "-y", "--profile", str(profile), "--today", "2027-01-10",
                     "--sources", str(cli.CONFIG / "sources.demo.yaml"), "--out", str(tmp_path / "r")])
    out = capsys.readouterr().out
    assert code == 0
    assert "Keywords:  ai, startup, pune" in out
    # "startup" and "maharashtra" were filled into the empty profile from the speech
    assert "'applicant_types': ['startup']" in out and "'region': 'maharashtra'" in out
    assert list((tmp_path / "r").glob("*.md"))
