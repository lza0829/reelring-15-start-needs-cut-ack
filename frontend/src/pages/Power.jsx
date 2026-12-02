import React, { useEffect, useState } from "react";
import { api } from "../api";

export default function Power() {
  const [cams, setCams] = useState([]);
  const [cid, setCid] = useState(1);
  const [rows, setRows] = useState([]);
  const [err, setErr] = useState("");

  const load = () => api("/掉电").then(setRows).catch((e) => setErr(e.message));
  useEffect(() => {
    api("/机位").then((list) => {
      setCams(list);
      if (list[0]) setCid(list[0].id);
    }).catch((e) => setErr(e.message));
    load();
  }, []);

  const cut = async () => {
    setErr("");
    try {
      await api("/掉电", { method: "POST", body: JSON.stringify({ camera_id: cid }) });
      await load();
    } catch (e) {
      setErr(e.message);
    }
  };

  const ack = async (id) => {
    setErr("");
    try {
      await api(`/掉电/${id}/核销`, { method: "POST" });
      await load();
    } catch (e) {
      setErr(e.message);
    }
  };

  return (
    <section className="sheet">
      <h2>掉电</h2>
      <div className="form-line">
        <select value={cid} onChange={(e) => setCid(Number(e.target.value))}>
          {cams.map((c) => (
            <option key={c.id} value={c.id}>{c.name}</option>
          ))}
        </select>
        <button onClick={cut}>模拟掉电</button>
      </div>
      {err && <p className="err">{err}</p>}
      <table>
        <thead>
          <tr><th>机位</th><th>片段</th><th>结果</th><th>核销</th><th>时间</th><th></th></tr>
        </thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.id}>
              <td>{r.camera_name}</td>
              <td className="mono">{r.segment_id ?? "—"}</td>
              <td>{r.result}</td>
              <td>{r.acked ? "已核销" : "未核销"}</td>
              <td className="mono">{r.at}</td>
              <td className="row-actions">
                {!r.acked && <button onClick={() => ack(r.id)}>核销</button>}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}
