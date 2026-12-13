import { useCallback, useEffect, useState } from "react";
import { api } from "./api";
import Library from "./components/Library";
import MeetingView from "./components/MeetingView";
import { setBusy } from "./session";
import type { Meeting, Settings } from "./types";

function routeFromHash(): string | null {
  const m = window.location.hash.match(/^#\/m\/([\w-]+)/);
  return m ? m[1] : null;
}

const isBusy = (m: Meeting) =>
  m.status === "queued" || m.status === "processing" || m.summary_status === "pending" || m.summary_status === "running";

export default function App() {
  const [meetingId, setMeetingId] = useState<string | null>(routeFromHash());
  const [meetings, setMeetings] = useState<Meeting[] | null>(null);
  const [settings, setSettings] = useState<Settings | null>(null);
  const [offline, setOffline] = useState(false);

  useEffect(() => {
    const onHash = () => setMeetingId(routeFromHash());
    window.addEventListener("hashchange", onHash);
    return () => window.removeEventListener("hashchange", onHash);
  }, []);

  useEffect(() => {
    api.settings().then(setSettings).catch(() => {});
  }, []);

  const refresh = useCallback(async () => {
    try {
      setMeetings(await api.list());
      setOffline(false);
    } catch {
      setOffline(true);
    }
  }, []);

  // One polling loop for the whole app: fast while something is processing.
  const anyBusy = meetings?.some(isBusy) ?? false;
  useEffect(() => {
    setBusy(anyBusy);
    refresh();
    const t = setInterval(refresh, anyBusy ? 1500 : 8000);
    return () => clearInterval(t);
  }, [anyBusy, refresh]);

  const meeting = meetingId ? meetings?.find((m) => m.id === meetingId) : undefined;

  return (
    <div className="app">
      <header className="topbar">
        <a href="#/" className="brand">
          <span aria-hidden>📝</span> Meeting Summary
        </a>
        {settings && (
          <span className="topbar-info">
            Whisper <b>{settings.whisper_model}</b> ·{" "}
            {settings.gemini_configured ? (
              <>
                Gemini <b>{settings.gemini_model}</b>
              </>
            ) : (
              <span className="warn">Gemini key not set — summaries disabled</span>
            )}
          </span>
        )}
      </header>
      {offline && <div className="banner error">The backend is not running. Start it again with start.bat / launch.py.</div>}
      <main className="main">
        {meetingId ? (
          meetings === null ? (
            <div className="empty">Loading…</div>
          ) : meeting ? (
            <MeetingView key={meeting.id} meeting={meeting} settings={settings} refresh={refresh} />
          ) : (
            <div className="empty">
              Meeting not found. <a href="#/">Back to library</a>
            </div>
          )
        ) : (
          <Library meetings={meetings} refresh={refresh} />
        )}
      </main>
    </div>
  );
}
