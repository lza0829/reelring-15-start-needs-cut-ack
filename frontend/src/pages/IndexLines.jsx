import React, { useEffect, useState } from "react";
import { api } from "../api";

export default function IndexLines() {
  const [rows, setRows] = useState([]);
  const [err, setErr] = useState("");
  useEffect(() => {
    api("/索引").then(setRows).catch((e) => setErr(e.message));
  }, []);
  return (
    <section className="sheet">
      <h2>索引</h2>
      {err && <p className="err">{err}</p>}
      <table>
        <thead>
          <tr><th>机位</th><th>片段序号</th><th>槽</th><th>文件状态</th><th>索引</th><th>时间</th></tr>
        </thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.id}>
              <td>{r.camera_name}</td>
              <td className="mono">{r.seq}</td>
              <td className="mono">{r.slot_no}</td>
              <td><span className={`tag tag-${r.seg_state}`}>{r.seg_state}</span></td>
              <td><span className={`tag tag-${r.state}`}>{r.state}</span></td>
              <td className="mono">{r.at}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}
