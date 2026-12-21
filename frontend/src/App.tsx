import { NavLink, Route, Routes } from "react-router-dom";
import { ChatPage } from "./pages/ChatPage";
import { HubsPage } from "./pages/HubsPage";

export default function App() {
  return (
    <>
      <header className="topbar">
        <h1>Weather Risk Agent</h1>
        <nav><NavLink to="/" end>Chat</NavLink><NavLink to="/hubs">Hubs</NavLink></nav>
      </header>
      <Routes>
        <Route path="/" element={<ChatPage />} />
        <Route path="/hubs" element={<HubsPage />} />
      </Routes>
    </>
  );
}
