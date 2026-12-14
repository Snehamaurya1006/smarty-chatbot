import { useState, useEffect, useRef } from "react";
import axios from "axios";
import { useParams, useNavigate } from "react-router-dom";
import {
  Plus,
  MessageSquare,
  Trash2,
  ArrowUp,
  PanelLeft,
  Sparkles,
  User,
  AlertCircle,
} from "lucide-react";
import "./App.css";

const API = "http://localhost:8000";
const MAX_CHARS = 120;

function App() {
  const [chats, setChats] = useState([]);
  const [currentChatId, setCurrentChatId] = useState(null);
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [showTooLongNotice, setShowTooLongNotice] = useState(false);
  const [sidebarOpen, setSidebarOpen] = useState(() =>
    typeof window !== "undefined" ? window.innerWidth >= 900 : true
  );
  const messagesEndRef = useRef(null);
  const textareaRef = useRef(null);
  const tooLongNoticeTimeoutRef = useRef(null);
  const [currentChatTitle, setCurrentChatTitle] = useState("New Chat");
  const { chatId: urlChatId } = useParams();
  const navigate = useNavigate();

  const showTooLongWarning = () => {
    setShowTooLongNotice(true);
    clearTimeout(tooLongNoticeTimeoutRef.current);
    tooLongNoticeTimeoutRef.current = setTimeout(() => {
      setShowTooLongNotice(false);
      tooLongNoticeTimeoutRef.current = null;
    }, 5000);
  };

  useEffect(() => {
    fetchChats();
  }, []);

  useEffect(
    () => () => clearTimeout(tooLongNoticeTimeoutRef.current),
    []
  );

  // URL se chat load karna
useEffect(() => {
  if (urlChatId) {
    const id = Number(urlChatId);
    setCurrentChatId(id);
    fetchMessages(id);
  } else {
    setCurrentChatId(null);
    setMessages([]);
    setCurrentChatTitle("New Chat");
  }
}, [urlChatId]);
const createNewChat = async () => {
    try {
      const res = await axios.post(`${API}/chats`, { title: "New Chat" });
      setChats((prev) => [res.data, ...prev]);
      setCurrentChatId(res.data.id);
      setMessages([]);
      setCurrentChatTitle("New Chat");
      if (window.innerWidth <= 768) {
        setSidebarOpen(false);
      }
    } catch (err) {
      console.error("Failed to create chat:", err);
    }
  };
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, loading]);

  const fetchChats = async () => {
    try {
      const res = await axios.get(`${API}/chats`);
      setChats(res.data);
    } catch (err) {
      console.error("Failed to fetch chats:", err);
    }
  };

 const fetchMessages = async (chatId) => {
  try {
    const res = await axios.get(`${API}/chats/${chatId}`);
    setMessages(res.data.messages || []);
    setCurrentChatTitle(res.data.title || "New Chat");
  } catch (err) {
    console.error("Failed to fetch messages:", err);
  }
};
  

  const selectChat = (chatId) => {
    navigate(`/c/${chatId}`);
    if (window.innerWidth <= 768) {
      setSidebarOpen(false);
    }
  };

  const deleteChat = async (id, e) => {
    e.stopPropagation();
    try {
      await axios.delete(`${API}/chats/${id}`);
      setChats((prev) => prev.filter((c) => c.id !== id));
      if (currentChatId === id) {
        navigate("/");
        setMessages([]);
      }
    } catch (err) {
      console.error("Failed to delete chat:", err);
    }
  };

  const sendMessage = async (e) => {
    if (e) e.preventDefault();
    const promptText = input.trim();
    if (!promptText || loading || promptText.length >= MAX_CHARS) return;

    let chatId = currentChatId;

    try {
      if (!chatId) {
        const res = await axios.post(`${API}/chats`, { title: "New Chat" });
        chatId = res.data.id;
        navigate(`/c/${chatId}`);            
        setChats((prev) => [res.data, ...prev]);
      }

      const userMessage = { role: "user", content: promptText, id: Date.now() };
      setMessages((prev) => [...prev, userMessage]);
      setInput("");
      if (textareaRef.current) {
        textareaRef.current.style.height = "auto";
      }
      setLoading(true);

      const res = await axios.post(`${API}/chats/${chatId}/messages`, {
        content: promptText,
      });
      setMessages((prev) => [...prev, res.data]);
      fetchChats();
    } catch (err) {
      console.error(err);
      const errorDetail = err.response?.data?.detail;
      setMessages((prev) => [
        ...prev,
        {
          id: Date.now() + 1,
          role: "assistant",
          content:
            err.response?.status === 422
              ? `Too long! Maximum limit is ${MAX_CHARS} characters.`
              : typeof errorDetail === "string"
              ? errorDetail
              : "Sorry, something went wrong while reaching Smarty Chatbot.",
        },
      ]);
    } finally {
      setLoading(false);
    }
  };

  const handleKeyDown = (e) => {
    if (
      input.length >= MAX_CHARS &&
      Array.from(e.key).length === 1 &&
      !e.ctrlKey &&
      !e.metaKey &&
      !e.altKey
    ) {
      e.preventDefault();
      showTooLongWarning();
      return;
    }

    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      sendMessage();
    }
  };

  const handlePaste = (e) => {
    const selectedLength = textareaRef.current
      ? textareaRef.current.selectionEnd - textareaRef.current.selectionStart
      : 0;
    const pastedText = e.clipboardData.getData("text");

    if (input.length - selectedLength + pastedText.length > MAX_CHARS) {
      showTooLongWarning();
    }
  };

  const handleInputResize = (e) => {
    const nextVal = e.target.value.slice(0, MAX_CHARS);
    setInput(nextVal);
    e.target.style.height = "auto";
    e.target.style.height = `${Math.min(e.target.scrollHeight, 160)}px`;
  };

  return (
    <div className="app">
      {sidebarOpen && (
        <button
          type="button"
          className="sidebar-backdrop"
          aria-label="Close sidebar"
          onClick={() => setSidebarOpen(false)}
        />
      )}

      {/* Sidebar */}
      <aside className={`sidebar ${sidebarOpen ? "open" : "closed"}`}>
        <div className="sidebar-top">
          <div className="brand">
            <div className="brand-icon">
              <Sparkles size={18} />
            </div>
            <span>Smarty Chatbot</span>
          </div>
          <button
            type="button"
            className="icon-btn"
            onClick={() => setSidebarOpen(false)}
            title="Close sidebar"
          >
            <PanelLeft size={18} />
          </button>
        </div>

        <button type="button" className="new-chat-btn" onClick={createNewChat}>
          <Plus size={17} />
          <span>New chat</span>
        </button>

        <div className="chat-section-label">Recent</div>
        <div className="chat-list">
          {chats.map((chat) => (
            <div
              key={chat.id}
              className={`chat-item ${currentChatId === chat.id ? "active" : ""}`}
              onClick={() => selectChat(chat.id)}
            >
              <MessageSquare size={15} className="chat-item-icon" />
              <span className="chat-title">{chat.title}</span>
              <button
                type="button"
                className="delete-btn"
                onClick={(e) => deleteChat(chat.id, e)}
                title="Delete chat"
              >
                <Trash2 size={14} />
              </button>
            </div>
          ))}
        </div>
      </aside>

      {/* Main Chat Area */}
      <main className="main">
       <header className="header">
        {!sidebarOpen && (
          <button
            type="button"
            className="icon-btn"
            onClick={() => setSidebarOpen(true)}
            title="Open sidebar"
          >
            <PanelLeft size={18} />
          </button>
        )}
        
        <div className="header-title">
          <Sparkles size={17} className="header-sparkle" />
          <h1>{currentChatId ? currentChatTitle : "Smarty Chatbot"}</h1>
        </div>
      </header>

        <div className="messages">
          {messages.length === 0 ? (
            <div className="empty-state">
              <div className="hero-logo">
                <Sparkles size={30} />
              </div>
              <h2>Smarty Chatbot</h2>
              <p>Ask anything, brainstorm ideas, or debug code.</p>
            </div>
          ) : (
            <div className="messages-container">
              {messages.map((msg) => (
                <div key={msg.id} className={`message-row ${msg.role}`}>
                  {msg.role === "assistant" && (
                    <div className="avatar ai-avatar">
                      <Sparkles size={16} />
                    </div>
                  )}
                  <div className="bubble">{msg.content}</div>
                  {msg.role === "user" && (
                    <div className="avatar user-avatar">
                      <User size={16} />
                    </div>
                  )}
                </div>
              ))}

              {loading && (
                <div className="message-row assistant">
                  <div className="avatar ai-avatar">
                    <Sparkles size={16} />
                  </div>
                  <div className="bubble typing">
                    <span className="dot" />
                    <span className="dot" />
                    <span className="dot" />
                  </div>
                </div>
              )}
              <div ref={messagesEndRef} />
            </div>
          )}
        </div>

        {/* Composer */}
        <div className="composer-wrapper">
          <form className="input-area" onSubmit={sendMessage}>
            <textarea
              ref={textareaRef}
              rows={1}
              maxLength={MAX_CHARS}
              value={input}
              onChange={handleInputResize}
              onKeyDown={handleKeyDown}
              onPaste={handlePaste}
              placeholder="Message Smarty Chatbot..."
              disabled={loading}
            />
            <button
              type="submit"
              className="send-btn"
              disabled={loading || !input.trim() || input.length >= MAX_CHARS}
              title="Send message"
            >
              <ArrowUp size={18} />
            </button>
          </form>
          {showTooLongNotice && (
            <p className="too-long-notice" role="status">
              <AlertCircle size={15} aria-hidden="true" />
              <span>Too long! Maximum limit is {MAX_CHARS} characters.</span>
            </p>
          )}
          <p className="disclaimer">
            Smarty Chatbot can make mistakes. Check important info.
          </p>
        </div>
      </main>
    </div>
  );
}

export default App;