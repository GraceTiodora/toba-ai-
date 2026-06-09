import "./App.css";
import { useEffect, useRef, useState } from "react";
import { Routes, Route, useLocation } from "react-router-dom";
import MapView from "./components/MapView";
import RouteMap from "./components/RouteMap";
import Navbar from "./components/Navbar";
import Sidebar from "./components/Sidebar";
import VisitedPage from "./pages/VisitedPage";
import AboutPage from "./pages/AboutPage";
import DestinationList from "./components/DestinationList";
import { sendMessage as apiSendMessage, saveUserLocation, getRoute } from "./services/api";
import AgenticTrace from "./components/AgenticTrace";
import SelectDestinationCard from "./components/SelectDestinationCard";
import ItineraryCard from "./components/ItineraryCard";
import OvertourismCard from "./components/OvertourismCard";

function ChatPage({
  messages,
  setMessages,
  input,
  setInput,
  sendMessage,
  handleInputKeyDown,
  showQuickActions,
  activeLocation,
  onSelectDestination,
  selectedDestination,
  chatSectionRef,
  messagesEndRef,
}) {
  const showHero = messages.length === 0;

  return (
    <div className="chat-page">
      <section className="conversation-shell" id="chat" ref={chatSectionRef}>
        {showHero && (
          <section className="hero-compact">
            <img src="/images/toba.jpg" alt="Danau Toba" />
            <div className="hero-compact-content">
              <span className="hello-tag">Halo! 👋</span>
              <h1>
                Saya <span>AI Toba</span>,
                <br />
                asisten virtual pariwisata
                <br />
                Danau Toba.
              </h1>
              <p>
                Tanyakan apa saja tentang destinasi, aktivitas, kuliner,
                <br />
                budaya, atau tips liburan. Saya siap membantu!
              </p>
            </div>
          </section>
        )}

        <div className="chat-container">
          {messages.map((msg, i) => (
            <div
              key={i}
              className={`chat-row ${msg.role}${msg.route || msg.routeData ? " chat-row-route" : ""}`}
            >
              {msg.text && !msg.route && !msg.routeData && (
                <>
                  {msg.overtourism ? (
                    <OvertourismCard data={msg.overtourism} />
                  ) : ((msg.text || "").toUpperCase().includes("ITINERARY")) || /\bHARI\s*1\b/i.test(msg.text) || msg.text.includes("📍 Hari") ? (
                    <ItineraryCard text={msg.text} />
                  ) : (
                    <div className="chat-bubble" style={{ whiteSpace: "pre-wrap" }}>
                      {msg.text}
                    </div>
                  )}
                </>
              )}

              {msg.destinations && (
                <div className="chat-destinations">
                  <DestinationList
                    data={{ destinations: msg.destinations }}
                    onSelectDestination={onSelectDestination}
                  />
                </div>
              )}

              {msg.route && (
                <div className="chat-map">
                  {msg.routeData ? (
                    <RouteMap data={msg.routeData} />
                  ) : (
                    <MapView
                      route={msg.route}
                      startCoords={msg.startCoords}
                      endCoords={msg.endCoords}
                    />
                  )}
                </div>
              )}

              {msg.impact && (
                <div className="chat-impact">
                  Crowd: {msg.impact.before} → {msg.impact.after}
                </div>
              )}

              {msg.trace && (
                <AgenticTrace trace={msg.trace} metrics={msg.metrics} />
              )}

              {msg.selectDestinationData && (
                <SelectDestinationCard data={msg.selectDestinationData} />
              )}

            </div>
          ))}

          <div ref={messagesEndRef} />

          {showQuickActions && (
            <>
              <div className="helper-title">Atau coba tanyakan ini</div>
              <div className="features-grid">
                <div className="feature-card" onClick={() => sendMessage("Rekomendasikan destinasi populer sekitar saya")}>
                  <div className="feature-icon feature-icon-green">📍</div>
                  <h3>Rekomendasi Destinasi</h3>
                  <p>Dapatkan destinasi populer sekitar kamu.</p>
                </div>

                <div className="feature-card" onClick={() => sendMessage("Buat itinerary 2 hari 1 malam di Samosir")}>
                  <div className="feature-icon feature-icon-blue">📅</div>
                  <h3>Rencana Perjalanan</h3>
                  <p>Buat itinerary 2 hari 1 malam di Samosir.</p>
                </div>

                <div className="feature-card" onClick={() => sendMessage("Cicipi makanan Batak yang wajib dicoba")}>
                  <div className="feature-icon feature-icon-orange">🍴</div>
                  <h3>Kuliner Khas</h3>
                  <p>Cicipi makanan Batak yang wajib dicoba.</p>
                </div>

                <div className="feature-card" onClick={() => sendMessage("Cara menuju Danau Toba dari Medan")}>
                  <div className="feature-icon feature-icon-purple">🚘</div>
                  <h3>Transportasi</h3>
                  <p>Cara menuju Danau Toba dari Medan.</p>
                </div>
              </div>
            </>
          )}
        </div>
      </section>

      <div className="chat-footer">
        <div className="chat-bar">
          <input
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={handleInputKeyDown}
            placeholder="Ketik pertanyaanmu di sini..."
          />
          <button onClick={() => sendMessage()} type="button">
            ↗
          </button>
        </div>

        <p className="chat-note">AI Toba dapat membuat kesalahan. Informasi penting, harap diverifikasi kembali.</p>
      </div>
    </div>
  );
}

function App() {
  const location = useLocation();
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState("");
  const [activeLocation, setActiveLocation] = useState(null);
  const [selectedDestination, setSelectedDestination] = useState(null);
  const [isSidebarOpen, setIsSidebarOpen] = useState(true);
  const [themeMode, setThemeMode] = useState("siang");
  const [gpsActive, setGpsActive] = useState(false);
  const [gpsLocation, setGpsLocation] = useState(null);
  const [locationError, setLocationError] = useState("");
  const chatSectionRef = useRef(null);
  const messagesEndRef = useRef(null);
  const [visitedDestinations, setVisitedDestinations] = useState(() => {
    const saved = localStorage.getItem("toba-visited");
    return saved ? JSON.parse(saved) : [];
  });

  useEffect(() => {
    document.body.dataset.theme = themeMode;
    return () => {
      delete document.body.dataset.theme;
    };
  }, [themeMode]);

  useEffect(() => {
    if (messagesEndRef.current) {
      messagesEndRef.current.scrollIntoView({ behavior: "smooth", block: "end" });
    }
  }, [messages.length]);

  const handleToggleGPS = (location) => {
    setLocationError("");
    setGpsLocation(location);
    setGpsActive(true);
    setActiveLocation({ name: "Lokasi Saya", ...location });
    saveUserLocation(location.lat, location.lng);
  };

  const requestCurrentLocation = () => {
    return new Promise((resolve, reject) => {
      if (!("geolocation" in navigator)) {
        const error = new Error("Browser tidak mendukung geolokasi.");
        setLocationError(error.message);
        reject(error);
        return;
      }

      navigator.geolocation.getCurrentPosition(
        (position) => {
          const loc = {
            lat: position.coords.latitude,
            lng: position.coords.longitude,
          };
          handleToggleGPS(loc);
          resolve(loc);
        },
        (error) => {
          const message = error?.message || "Gagal mendapatkan lokasi. Pastikan izin lokasi diaktifkan.";
          console.warn("Geolocation denied or failed:", message);
          setLocationError(message);
          reject(error);
        },
        { enableHighAccuracy: true, timeout: 10000, maximumAge: 60000 }
      );
    });
  };

  const exampleLocations = {
    "berastagi": { lat: 2.96833, lng: 98.51833 },
    "sibayak": { lat: 2.95, lng: 98.50 },
    "tip top": { lat: 2.18956, lng: 98.67428 },
    "merdeka": { lat: 2.20559, lng: 98.67003 },
    "polda": { lat: 2.19945, lng: 98.68087 },
  };

  const geocodeLocation = async (locationString) => {
    try {
      const viewbox = "95.0,-11.0,141.0,6.0";
      const response = await fetch(
        `https://nominatim.openstreetmap.org/search?q=${encodeURIComponent(
          locationString
        )}&format=json&limit=1&countrycodes=id&viewbox=${viewbox}&bounded=1`
      );
      const data = await response.json();

      if (data.length > 0) {
        const result = {
          lat: parseFloat(data[0].lat),
          lng: parseFloat(data[0].lon),
        };
        console.log(`Geocoded "${locationString}" →`, result);
        return result;
      }
      console.warn(`Geocoding failed for "${locationString}"`);
      return null;
    } catch (error) {
      console.error("Geocoding error:", error);
      return null;
    }
  };

  const parseLocation = async (locationString) => {
    const normalized = locationString.toLowerCase().trim();

    if (exampleLocations[normalized]) {
      return exampleLocations[normalized];
    }

    const coordMatch = locationString.match(
      /(-?\d+\.?\d*)\s*[,\s]\s*(-?\d+\.?\d*)/
    );
    if (coordMatch) {
      return {
        lat: parseFloat(coordMatch[1]),
        lng: parseFloat(coordMatch[2]),
      };
    }

    return await geocodeLocation(locationString);
  };

  const handleRouteRequest = async (text, useActiveLocation = false) => {
    const lower = text.toLowerCase();
    if (!lower.includes("rute") && !lower.includes("jarak") && !useActiveLocation) return null;

    let startLocationStr;
    let endLocationStr;
    let startCoords = null;

    if (useActiveLocation && activeLocation) {
      startLocationStr = activeLocation.name || "Lokasi Saya";
      startCoords = { lat: activeLocation.lat, lng: activeLocation.lng };

      const routePattern = /(?:rute|jarak).*?\bke\b\s+(.+?)(?:\s*[?!.])?\s*$/i;
      const match = text.match(routePattern);
      endLocationStr = match ? match[1]?.trim() : null;
    } else {
      const routePattern = /(?:rute|jarak)\s+(?:dari\s+)?(.+?)\s+ke\s+(.+?)(?:\s*[?!.])?\s*$/i;
      const match = text.match(routePattern);

      if (!match) {
        console.log("Route pattern not matched");
        return null;
      }

      startLocationStr = match[1]?.trim();
      endLocationStr = match[2]?.trim();
    }

    if (startLocationStr) startLocationStr = startLocationStr.replace(/[!?.]*$/, "").trim();
    if (endLocationStr) endLocationStr = endLocationStr.replace(/[!?.]*$/, "").trim();

    console.log("Parsed input - Start:", startLocationStr, "End:", endLocationStr);

    if (!startLocationStr || !endLocationStr) {
      return null;
    }

    try {
      if (!startCoords) {
        startCoords = await parseLocation(startLocationStr);
      }
      const endCoords = await parseLocation(endLocationStr);

      console.log("Geocoded coords - Start:", startCoords, "End:", endCoords);

      if (!startCoords || !endCoords) {
        return {
          error: `Lokasi tidak ditemukan: "${startLocationStr}" atau "${endLocationStr}". Format: "rute dari medan ke sibolga" atau aktifkan GPS lalu ketik "rute ke sibolga"`,
        };
      }

      const routeData = await getRoute(startCoords, endCoords);

      if (!routeData.routes || routeData.routes.length === 0) {
        return { error: "Rute tidak ditemukan antara kedua lokasi" };
      }

      const route = routeData.routes[0];
      const distance = (route.summary.distance / 1000).toFixed(2);
      const duration = Math.round(route.summary.duration / 60);
      const routeGeometry = route.geometry || [];

      console.log("Route ready - distance:", distance, "km, geometry points:", routeGeometry.length);

      return {
        success: true,
        distance,
        duration,
        startLocationStr,
        endLocationStr,
        routeGeometry: routeGeometry,
        startCoords,
        endCoords,
      };
    } catch (error) {
      console.error("Route request error:", error);
      return {
        error: `Error: ${error.message}`,
      };
    }
  };

  const addToVisited = (destination) => {
    if (!destination || !destination.name) return;
    setVisitedDestinations((prev) => {
      const exists = prev.find((d) => d.name === destination.name);
      if (exists) return prev;
      const updated = [
        { ...destination, visitedAt: new Date().toISOString() },
        ...prev,
      ];
      localStorage.setItem("toba-visited", JSON.stringify(updated));
      return updated;
    });
  };

  const handleSelectDestination = (destination) => {
    setSelectedDestination(destination);
    addToVisited(destination);
    // Send select intent to backend
    sendMessage(`Pilih ${destination.name}`, destination);
  };

  const sendMessage = async (customText, destinationPayload = null) => {
    const text = customText || input;
    if (!text) return;

    chatSectionRef.current?.scrollIntoView({ behavior: "smooth", block: "start" });

    setMessages((prev) => [...prev, { role: "user", text }]);

    const useActiveForRoute = activeLocation && text.toLowerCase().includes("rute") && text.toLowerCase().includes("ke");
    const routeResult = await handleRouteRequest(text, useActiveForRoute);

    if (routeResult) {
      if (routeResult.error) {
        setMessages((prev) => [
          ...prev,
          { role: "bot", text: `❌ ${routeResult.error}` },
        ]);
      } else {
        setMessages((prev) => [
          ...prev,
          {
            role: "bot",
            text: `✅ Rute dari ${routeResult.startLocationStr} ke ${routeResult.endLocationStr}:\n📍 Jarak: ${routeResult.distance} km\n⏱️ Durasi: ${routeResult.duration} menit`,
            route: routeResult.routeGeometry,
            startCoords: routeResult.startCoords,
            endCoords: routeResult.endCoords,
          },
        ]);
      }
      setInput("");
      return;
    }

    try {
      // Build mobile data from GPS if available
      let mobileData = null;
      if (gpsLocation) {
        mobileData = {
          data_source: "app_gps",
          device_lat: gpsLocation.lat,
          device_lng: gpsLocation.lng,
          sample_size: 100,
        };
      }

      const data = await apiSendMessage(text, destinationPayload, mobileData);

      console.log("📡 RAW API RESPONSE:", {
        hasReply: !!data.reply,
        intent: data.intent,
        hasData: !!data.data,
        dataKeys: data.data ? Object.keys(data.data) : [],
        fullResponse: data,
      });

      if (data.reply || (data.intent === "recommendation" && data.data?.destinations)) {
        const botMsg = {
          role: "bot",
          text:
            data.intent === "select_destination"
              ? `✅ ${data.data?.selected_destination?.name || "Destinasi"} berhasil dipilih.`
              : data.reply,
        };

        // If recommendation intent, render destinations only for generic recommendation lists
        if (data.intent === "recommendation" && data.data?.destinations) {
          botMsg.destinations = data.data.destinations;
        }

        if (data.intent === "recommendation" && data.data?.overtourism) {
          botMsg.text = data.reply;
          botMsg.overtourism = data.data.overtourism;
        }

        // If select_destination intent, show follow-up options
        if (data.intent === "select_destination") {
          // Pass all select_destination data for rendering detailed card
          if (data.data) {
            botMsg.selectDestinationData = data.data;
          }
          botMsg.followUpText = data.data?.followUpText || "Kalau mau lanjut, cukup tulis saja: apakah kamu mau saya buat estimasi biaya untuk berapa orang, berapa hari, dan transportasi apa yang dipakai? Atau mau cari rute, penginapan, dan UMKM di sekitar destinasi ini.";
          setSelectedDestination(data.data?.selected_destination || null);
          addToVisited(data.data?.selected_destination);
        }

        if (data.data?.followUpText) {
          botMsg.followUpText = data.data.followUpText;
        }

        if (data.data?.followUpOptions) {
          botMsg.followUpOptions = data.data.followUpOptions;
        }

        // If route intent from backend
        if (data.intent === "route" && data.data?.route) {
          console.log("🛣️ Route intent detected");
          console.log("   Backend data:", {
            hasRoute: !!data.data.route,
            hasRouteOptions: !!data.data.routeOptions,
            hasFastestMode: !!data.data.fastestMode,
            fastestMode: data.data.fastestMode,
            allDataKeys: Object.keys(data.data),
          });

          botMsg.text = "";
          
          botMsg.route = data.data.route;
          botMsg.startCoords = data.data.start;
          botMsg.endCoords = data.data.end;
          // Pass complete route data for RouteMap component
          botMsg.routeData = {
            route: data.data.route,
            routeOptions: data.data.routeOptions,
            fastestMode: data.data.fastestMode,
            start: data.data.start,
            end: data.data.end,
            destination_name: data.data.destination_name,
          };
          // Add trace if available
          if (data.data.trace) {
            botMsg.trace = data.data.trace;
          }
          console.log("   RouteData to pass to RouteMap:", botMsg.routeData);
          console.log("   msg.route exists?", !!botMsg.route);
          console.log("   msg.routeData exists?", !!botMsg.routeData);
        }

        // Add trace and metrics if available, except for overtourism result cards
        if (data.data?.trace && !botMsg.trace && data.intent !== "select_destination" && !data.data?.overtourism) {
          botMsg.trace = data.data.trace;
        }
        if (data.data?.metrics && !botMsg.metrics) {
          botMsg.metrics = data.data.metrics;
        }

        console.log("✅ Setting message:", {
          hasRoute: !!botMsg.route,
          hasRouteData: !!botMsg.routeData,
          hasDestinations: !!botMsg.destinations,
        });

        setMessages((prev) => [...prev, botMsg]);
      }

      if (data.data?.route && data.intent !== "route") {
        setMessages((prev) => [
          ...prev,
          { role: "bot", route: data.data.route },
        ]);
      }

        if (data.data?.impact) {
          setMessages((prev) => [
            ...prev,
            { role: "bot", impact: data.data.impact },
          ]);
        }

    } catch {
      setMessages((prev) => [
        ...prev,
        { role: "bot", text: "Server error, backend lagi lucak." },
      ]);
    }

    setInput("");
  };

  const handleInputKeyDown = (event) => {
    if (event.key === "Enter") {
      event.preventDefault();
      sendMessage();
    }
  };

  const showQuickActions = messages.length === 0 && !input.trim();

  const isChatPage = location.pathname === "/";

  return (
    <div className={`app-shell ${isSidebarOpen ? "sidebar-open" : "sidebar-collapsed"} ${themeMode === "malam" ? "theme-night" : "theme-day"}`}>
      <Sidebar
        isOpen={isSidebarOpen}
        onToggle={() => setIsSidebarOpen((prev) => !prev)}
        themeMode={themeMode}
        onToggleTheme={() => setThemeMode((prev) => (prev === "siang" ? "malam" : "siang"))}
        gpsActive={gpsActive}
        location={gpsLocation}
        onRequestLocation={requestCurrentLocation}
      />

      <main className="main-panel">
        {isChatPage && <Navbar activeLocation={activeLocation} onRequestLocation={requestCurrentLocation} />}

        <Routes>
          <Route
            path="/"
            element={
              <ChatPage
                messages={messages}
                setMessages={setMessages}
                input={input}
                setInput={setInput}
                sendMessage={sendMessage}
                handleInputKeyDown={handleInputKeyDown}
                showQuickActions={showQuickActions}
                activeLocation={activeLocation}
                onSelectDestination={handleSelectDestination}
                selectedDestination={selectedDestination}
                chatSectionRef={chatSectionRef}
                messagesEndRef={messagesEndRef}
              />
            }
          />
          <Route path="/riwayat" element={<VisitedPage />} />
          <Route path="/about" element={<AboutPage />} />
        </Routes>
      </main>
    </div>
  );
}

export default App;

