import React from "react";
import { NavLink, Route, Routes } from "react-router-dom";
import RingFace from "./pages/RingFace";
import Cameras from "./pages/Cameras";
import Ingest from "./pages/Ingest";
import Segments from "./pages/Segments";
import IndexLines from "./pages/IndexLines";
import Power from "./pages/Power";
import CardFace from "./pages/CardFace";
import Rules from "./pages/Rules";

const links = [
  ["/", "环面"],
  ["/cams", "机位"],
  ["/ingest", "采集"],
  ["/segments", "片段"],
  ["/index", "索引"],
  ["/power", "掉电"],
  ["/card", "卡面"],
  ["/rules", "环规"],
];

export default function App() {
  return (
    <div className="bezel">
      <header className="plate">
        <span className="rec-dot" aria-hidden />
        <div>
          <div className="plate-name">环录匣</div>
          <div className="plate-sub">画面写进环上的片段。卡满了盖掉最旧的，掉电时索引还没写上，文件和索引不能各说各的。</div>
        </div>
      </header>
      <main className="stage">
        <Routes>
          <Route path="/" element={<RingFace />} />
          <Route path="/cams" element={<Cameras />} />
          <Route path="/ingest" element={<Ingest />} />
          <Route path="/segments" element={<Segments />} />
          <Route path="/index" element={<IndexLines />} />
          <Route path="/power" element={<Power />} />
          <Route path="/card" element={<CardFace />} />
          <Route path="/rules" element={<Rules />} />
        </Routes>
      </main>
      <nav className="dock">
        {links.map(([to, label]) => (
          <NavLink key={to} to={to} end={to === "/"} className={({ isActive }) => (isActive ? "dock-on" : "")}>
            {label}
          </NavLink>
        ))}
      </nav>
    </div>
  );
}
