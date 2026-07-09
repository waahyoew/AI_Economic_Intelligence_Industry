import React from 'react';

const Navbar = () => {
  return (
    <header className="bg-card border-b border-border fixed top-0 w-full z-20 h-16 flex items-center px-6 justify-between shadow-sm">
      <div className="flex items-center gap-3">
        <img 
          src="/logo_AI_Economic_Intelligence.svg" 
          alt="AI Economic Intelligence Logo" 
          className="w-8 h-8 object-contain"
        />
        <h1 className="text-xl font-bold text-white tracking-tight">AI Economic Intelligence</h1>
      </div>
      <div className="flex items-center gap-4">
        <span className="text-sm font-medium text-gray-400">v1.0.0</span>
        <div className="w-8 h-8 rounded-full bg-gray-800 border border-gray-700 flex items-center justify-center">
          <span className="text-xs font-bold text-gray-300">AD</span>
        </div>
      </div>
    </header>
  );
};

export default Navbar;
