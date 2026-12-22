import { useEffect, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Clipboard, Users } from "lucide-react";
import { Button } from "./components/ui/button";
import { api, num, stamp } from "./types";
import type { CommunityMission, Controls, Place, Report } from "./types";
export function Community({
  r,
  scope,
  controls,
}: {
  controls: Controls;
  r: Report;
  scope: { session?: string; place?: Place };
}) {
  const tutorial = !!scope.session;
  const [credential, setCredential] = useState(""),
    [notice, N] = useState(""),
    [busy, B] = useState(false),
    [ref, R] = useState(""),
    [desc, D] = useState("");
  const list = useQuery({
    queryKey: ["missions", scope],
    queryFn: () => api<CommunityMission[]>("community/missions", scope),
    refetchInterval: 30000,
  });
  useEffect(()=>{if(location.hash){const frame=requestAnimationFrame(()=>document.getElementById(location.hash.slice(1))?.scrollIntoView());return()=>cancelAnimationFrame(frame)}},[list.data])
  async function perform(path: string, body: object, join = false) {
    B(true);
    N("");
    try {
      let token = credential;
      if (join && !tutorial && !token) {
        token = sessionStorage.getItem("aerocipher_volunteer") ?? "";
        if (!token) {
          const id = await api<{ token: string }>("community/accounts", {});
          token = id.token;
          sessionStorage.setItem("aerocipher_volunteer", token);
        }
      }
      await api(path, body, token);
      await list.refetch();
      N("Saved.");
    } catch (e) {
      N(String(e));
    } finally {
      B(false);
    }
  }
  const act = (mid: string, action: string, outcome = "") =>
    perform(
      "community/activity",
      {
        session: scope.session,
        mission: mid,
        action,
        reference: ref,
        description: desc,
        outcome,
      },
      action === "join",
    );
  return (
    <>
      <section className="panel">
        <div className="eyebrow">
          <Users size={15} /> COMMUNITY ACTION
        </div>
        <h2>Evidence-based missions</h2>
        <p>
          Joining records interest. Operational progress requires a documented
          outcome and independent review.
        </p>
        {!tutorial && (
          <label className="field">
            Organizer or reviewer credential
            <input
              type="password"
              autoComplete="off"
              value={credential}
              onChange={(e) => setCredential(e.target.value)}
              placeholder="Required to organize or verify"
            />
          </label>
        )}
        {r.missions.length ? (
          r.missions.map((m) => (
            <article className="mission" key={m.key} id={m.plan?"proposed-plan":undefined}>
              <h3>{m.title}</h3>
              <p>{m.objective}</p>
              <blockquote>{m.evidence}</blockquote>{m.plan&&<p>Proposed activities · {m.plan.selected.map(a=>a.name+' '+a.level+'%').join(', ')} · ₹{num(m.plan.cost)} · modeled avoided PM2.5 {num(m.plan.low,2)}–{num(m.plan.high,2)} kg.</p>}
              <p>Suggested organizer · {m.organizer}</p>
              <Button
                disabled={busy}
                onClick={() =>
                  perform("community/publish", { ...scope, controls, mission_key: m.key })
                }
              >
                Create mission
              </Button>
            </article>
          ))
        ) : (
          <p>Current evidence does not meet any mission trigger.</p>
        )}
      </section>
      <section className="panel">
        <h2>Organized initiatives</h2>
        {list.isLoading ? (
          <p>Loading missions…</p>
        ) : list.error ? (
          <p role="alert">{String(list.error)}</p>
        ) : !list.data?.length ? (
          <p>No organized initiatives for this location yet.</p>
        ) : (
          list.data.map((m) => (
            <article className="mission" key={m.id} id={"mission-" + m.id}>
              <h3>{m.title}</h3>
              <p>
                {m.status} · {m.participants} registered participant(s)
              </p>
              {m.evidence.plan&&<p>Planning estimate · {num(m.evidence.plan.kg,2)} kg potentially avoided PM2.5. Confirm with local activity records.</p>}
              {m.evidence.baseline_ground!=null&&<p>Ground baseline {num(m.evidence.baseline_ground)} µg/m³ at {stamp(m.evidence.baseline_at)}. {JSON.stringify(m.evidence.baseline_sites)===JSON.stringify([...new Set(r.truth.audit.filter(x=>x.accepted).map(x=>x.origin))].sort())&&Date.parse(r.truth.valid_at??'')>Date.parse(m.evidence.baseline_at??'')?'Latest comparable station median '+num(r.truth.value)+' µg/m³. Change alone cannot establish mission impact.':'Awaiting a subsequent comparable station hour.'}</p>}
              <div className="toolbar">
                <Button
                  variant="outline"
                  disabled={busy}
                  onClick={() => act(m.id, "join")}
                >
                  Join mission
                </Button>
                {!tutorial && (
                  <Button
                    variant="outline"
                    onClick={async () => {
                      try {
                        const url = new URL("/community", location.origin);
                        url.searchParams.set("cityLat", String(r.place.lat));
                        url.searchParams.set("cityLon", String(r.place.lon));
                        url.hash = "mission-" + m.id;
                        await navigator.clipboard.writeText(url.href);
                        N("Invitation copied.");
                      } catch {
                        N("Clipboard unavailable.");
                      }
                    }}
                  >
                    <Clipboard size={15} />
                    Copy invitation
                  </Button>
                )}
              </div>
              <details>
                <summary>Operational verification</summary>
                <label className="field">
                  Document reference
                  <input
                    value={ref}
                    onChange={(e) => R(e.target.value)}
                    placeholder={
                      tutorial
                        ? "Simulated municipal record ID"
                        : "Public HTTPS document URL"
                    }
                  />
                </label>
                <label className="field">
                  Documented outcome
                  <input
                    value={desc}
                    onChange={(e) => D(e.target.value)}
                    placeholder="Activity, quantity and date"
                  />
                </label>
                <Button
                  variant="outline"
                  disabled={busy}
                  onClick={() => act(m.id, "submit")}
                >
                  Submit record
                </Button>
                {m.outcomes.map((o) => (
                  <div className="line" key={o.id}>
                    <div>
                      <strong>{o.description}</strong>
                      <small>
                        {o.reference} · {o.status}
                      </small>
                    </div>
                    {o.status === "pending" && (
                      <Button
                        disabled={busy}
                        onClick={() => act(m.id, "verify", o.id)}
                      >
                        {tutorial
                          ? "Simulate independent review"
                          : "Verify document"}
                      </Button>
                    )}
                  </div>
                ))}
              </details>
            </article>
          ))
        )}
      </section>
      {notice && (
        <div role="status" className="notice">
          {notice}
        </div>
      )}
    </>
  );
}
