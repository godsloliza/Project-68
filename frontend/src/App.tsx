import { useEffect, useState } from "react";

export default function App() {
  const [status, setStatus] = useState("กำลังเชื่อมต่อ...");

  useEffect(() => {
    fetch("http://127.0.0.1:8000/api/health")
      .then((r) => r.json())
      .then((d) => setStatus(d.status))
      .catch(() => setStatus("เชื่อมต่อไม่ได้"));
  }, []);

  return <h1>Backend: {status}</h1>;
}