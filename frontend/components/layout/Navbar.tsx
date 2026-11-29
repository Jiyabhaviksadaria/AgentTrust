import { MenuItem } from "../ui/menu";
import { useEffect, useState } from "react";
import { useSelector, useDispatch } from "react-redux";
import { useNavigate } from "react-router-dom";
import { logout } from "../../store/slices/authSlice";
import { selectIsAuthenticated } from "../../store/selectors";

export default function Navbar() {
  const navigate = useNavigate();
  const isAuthenticated = useSelector(selectIsAuthenticated);
  const dispatch = useDispatch();
  const [showLogout, setShowLogout] = useState(false);

  useEffect(() => {
    if (isAuthenticated) setShowLogout(true);
  }, [isAuthenticated]);

  return (
    <nav>
      <div className="navbar-left">
        <a href="/" className="navbar-logo">
          <img
            src="/agenttrust-logo.svg"
            alt="AgentTrust"
          />
        </a>
      </div>

      <div className="navbar-center">
        <ul className="navbar-nav">
          <li className="navbar-item">
            <a href="/">Overview</a>
          </li>
          <li className="navbar-item">
            <a href="/dashboard">Research Dashboard</a>
          </li>
          <li className="navbar-item">
            <a href="/capabilities">Capabilities</a>
          </li>
          <li className="navbar-item">
            <a href="/threat-model">Threat Model</a>
          </li>
          <li className="navbar-item">
            <a href="/compare">Compare</a>
          </li>
          <li className="navbar-item">
            <a href="/add-agent">Connect Agent</a>
          </li>
          <li className="navbar-item">
            <a href="/eval-engine">Eval Engine</a>
          </li>
        </ul>
      </div>

      <div className="navbar-right">
        {showLogout && (
          <div className="navbar-actions">
            <button onClick={() => dispatch(logout())} className="btn-logout">
              Logout
            </button>
          </div>
        )}
      </div>
    </nav>
  );
}