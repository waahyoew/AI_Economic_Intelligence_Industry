import React from 'react';
import { NavLink } from 'react-router-dom';
import { LayoutDashboard, Newspaper, BarChart2, Briefcase, MessageSquare } from 'lucide-react';

const Sidebar = () => {
  const navItems = [
    { name: 'Dashboard', path: '/', icon: <LayoutDashboard size={20} /> },
    { name: 'News Feed', path: '/news', icon: <Newspaper size={20} /> },
    { name: 'Analysis', path: '/analysis', icon: <BarChart2 size={20} /> },
    { name: 'Recommendations', path: '/recommendations', icon: <Briefcase size={20} /> },
    { name: 'Chatbot', path: '/chatbot', icon: <MessageSquare size={20} /> },
  ];

  return (
    <aside className="w-64 bg-card border-r border-border h-full flex flex-col fixed left-0 top-0 pt-16 z-10">
      <div className="p-4 flex-1">
        <ul className="space-y-2">
          {navItems.map((item) => (
            <li key={item.path}>
              <NavLink
                to={item.path}
                className={({ isActive }) =>
                  `flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition-all duration-200 ${
                    isActive
                      ? 'bg-blue-500/10 text-primary border border-blue-500/20'
                      : 'text-gray-400 hover:bg-gray-800 hover:text-gray-200 border border-transparent'
                  }`
                }
              >
                <span className={({ isActive }) => isActive ? "text-primary" : "text-gray-500"}>
                  {item.icon}
                </span>
                {item.name}
              </NavLink>
            </li>
          ))}
        </ul>
      </div>
    </aside>
  );
};

export default Sidebar;
