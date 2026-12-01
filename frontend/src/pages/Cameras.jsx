import React, { useEffect, useState } from "react";
import { api } from "../api";

export default function Cameras() {
  const [rows, setRows] = useState([]);
  const [name, setName] = useState("");
  const [mount, setMount] = useState("侧向");
  const [err, setErr] = useState("");

  const load = () => api("/机位").then(setRows).catch((e) => setErr(e.message));
  useEffect(() => { load(); }, []);

  const act = async (path, body) => {
    setErr("");
    try {
      await api(path, { method: "POST", body: body ? JSON.stringify(body) : undefined });
      setName("");
      await load();
    } catch (e) {
      setErr(e.message);
    }
  };

  return (
    <section className="sheet">
      <h2>机位</h2>
      <div className="form-line">
        <input placeholder="名称" value={name} onChange={(e) => setName(e.target.value)} />
        <input placeholder="安装位" value={mount} onChange={(e) => setMount(e.target.value)} />
        <button onClick={() => name.trim() && act("/机位", { name: name.trim(), mount: mount.trim() || "侧向" })}>登记</button>
      </div>
      {err && <p className="err">{err}</p>}
      <table>
        <thead>
          <tr><th>名称</th><th>安装</th><th>卡</th><th>槽</th><th>状态</th><th></th></tr>
        </thead>
        <tbody>
          {rows.map((c) => (
            <tr key={c.id}>
              <td>{c.name}</td>
              <td>{c.mount}</td>
              <td>{c.card_label}</td>
              <td className="mono">{c.slot_count}</td>
              <td><span className={`tag tag-${c.rec_state}`}>{c.rec_state}</span></td>
              <td className="row-actions">
                <button onClick={() => act(`/机位/${c.id}/开录`)}>开录</button>
                <button className="ghost" onClick={() => act(`/机位/${c.id}/停录`)}>停录</button>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}
