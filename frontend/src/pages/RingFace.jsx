import React, { useEffect, useState } from "react";
import { api } from "../api";

export default function RingFace() {
  const [cams, setCams] = useState([]);
  const [cid, setCid] = useState(1);
  const [face, setFace] = useState(null);
  const [err, setErr] = useState("");

  useEffect(() => {
    api("/机位").then(setCams).catch((e) => setErr(e.message));
  }, []);

  useEffect(() => {
    api(`/环面?camera_id=${cid}`).then(setFace).catch((e) => setErr(e.message));
  }, [cid]);

  const slots = face?.slots || [];
  return (
    <section className="sheet">
      <h2>环面</h2>
      <div className="form-line">
        <select value={cid} onChange={(e) => setCid(Number(e.target.value))}>
          {cams.map((c) => (
            <option key={c.id} value={c.id}>{c.name}</option>
          ))}
        </select>
        {face && <span>卡满策略 {face.rules.full_policy} · 每段 {face.rules.frames_per_seg} 帧</span>}
      </div>
      {err && <p className="err">{err}</p>}
      {face && (
        <div className="dial-wrap">
          <div className="dial">
            <div className="dial-hub">
              {face.camera.name}
              <br />
              <span className={`tag tag-${face.camera.rec_state}`}>{face.camera.rec_state}</span>
            </div>
            {slots.map((s, i) => {
              const ang = (Math.PI * 2 * i) / slots.length - Math.PI / 2;
              const x = 130 + Math.cos(ang) * 108;
              const y = 130 + Math.sin(ang) * 108;
              return (
                <div key={s.slot_no} className="slot-chip" style={{ left: x, top: y }}>
                  {s.slot_no} {s.state}
                </div>
              );
            })}
          </div>
          <table>
            <thead>
              <tr><th>槽</th><th>片段</th><th>帧</th><th>文件</th><th>索引</th></tr>
            </thead>
            <tbody>
              {slots.map((s) => (
                <tr key={s.slot_no}>
                  <td className="mono">{s.slot_no}</td>
                  <td className="mono">{s.seq ?? "—"}</td>
                  <td>{s.frames}</td>
                  <td><span className={`tag tag-${s.state}`}>{s.state}</span></td>
                  <td>{s.index_state ? <span className={`tag tag-${s.index_state}`}>{s.index_state}</span> : "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}
