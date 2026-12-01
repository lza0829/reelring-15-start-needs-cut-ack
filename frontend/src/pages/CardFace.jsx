import React, { useEffect, useState } from "react";
import { api } from "../api";

export default function CardFace() {
  const [rows, setRows] = useState([]);
  const [err, setErr] = useState("");
  useEffect(() => {
    api("/卡面").then(setRows).catch((e) => setErr(e.message));
  }, []);
  return (
    <section className="sheet">
      <h2>卡面</h2>
      {err && <p className="err">{err}</p>}
      <table>
        <thead>
          <tr><th>卡</th><th>机位</th><th>槽数</th><th>已封口</th><th>在写</th><th>空洞</th><th>录制</th></tr>
        </thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.id}>
              <td>{r.label}</td>
              <td>{r.camera_name}</td>
              <td className="mono">{r.slot_count}</td>
              <td>{r.sealed}</td>
              <td>{r.writing}</td>
              <td>{r.holes}</td>
              <td><span className={`tag tag-${r.rec_state}`}>{r.rec_state}</span></td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}
