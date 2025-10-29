import React, { useState } from 'react';
import { Send, RotateCcw, Globe, LogOut, Heart, ShoppingCart, Zap } from 'lucide-react';

export default function BrainSAITChatbot() {
  const [messages, setMessages] = useState([
    {
      id: 1,
      sender: 'bot',
      text: 'مرحباً بك في BrainSAIT! 👋 Welcome to BrainSAIT Assistant. How can I help you learn today?',
      regenerable: false,
      variant: 'standard'
    }
  ]);
  const [inputValue, setInputValue] = useState('');
  const [language, setLanguage] = useState('en');
  const [selectedTemplate, setSelectedTemplate] = useState(null);
  const [isLoading, setIsLoading] = useState(false);
  const [userRole, setUserRole] = useState('free');
  const [showTemplates, setShowTemplates] = useState(true);
  const [regenerationVariant, setRegenerationVariant] = useState(null);

  const templates = [
    { 
      id: 1, 
      title: 'AI Tools 101', 
      category: 'AI', 
      price: 'Free', 
      icon: '🤖',
      locked: false,
      description: 'Introduction to AI fundamentals'
    },
    { 
      id: 2, 
      title: 'Data Pipeline Guide', 
      category: 'Data', 
      price: '49 SAR', 
      icon: '📊',
      locked: userRole === 'free',
      description: 'Build scalable data workflows'
    },
    { 
      id: 3, 
      title: 'Automation Basics', 
      category: 'Automation', 
      price: '29 SAR', 
      icon: '⚙️',
      locked: userRole === 'free',
      description: 'Automate repetitive tasks'
    },
    { 
      id: 4, 
      title: 'Advanced Coding', 
      category: 'Coding', 
      price: '99 SAR', 
      icon: '💻',
      locked: userRole === 'free',
      description: 'Master advanced programming patterns'
    },
    { 
      id: 5, 
      title: 'Design Systems', 
      category: 'Design', 
      price: '59 SAR', 
      icon: '🎨',
      locked: userRole === 'free',
      description: 'Create cohesive design systems'
    }
  ];

  const regenerationStrategies = [
    { id: 'vary', label: 'Different Angle', emoji: '🔄' },
    { id: 'longer', label: 'More Detailed', emoji: '📚' },
    { id: 'shorter', label: 'Concise Version', emoji: '⚡' },
    { id: 'simpler', label: 'Easier to Understand', emoji: '✨' }
  ];

  const handleSendMessage = async () => {
    if (!inputValue.trim()) return;

    // Add user message
    const userMsg = {
      id: messages.length + 1,
      sender: 'user',
      text: inputValue,
      templateContext: selectedTemplate
    };
    setMessages(prev => [...prev, userMsg]);
    setInputValue('');
    setIsLoading(true);
    setRegenerationVariant(null);

    // Simulate AI response with template context
    setTimeout(() => {
      const templateInfo = selectedTemplate 
        ? `\n\n📚 **Template Context: ${templates.find(t => t.id === selectedTemplate)?.title}**\nThis response incorporates key concepts from the selected template to give you practical insights.`
        : '';

      const botMsg = {
        id: messages.length + 2,
        sender: 'bot',
        text: `I'll help you with that! ${selectedTemplate ? `Based on the "${templates.find(t => t.id === selectedTemplate)?.title}" template, ` : ''}here's my recommendation:\n\n• First, understand the fundamentals\n• Then apply them to your specific use case\n• Finally, iterate and optimize\n\nWould you like me to elaborate on any of these steps?${templateInfo}`,
        regenerable: true,
        variant: regenerationVariant || 'standard'
      };
      setMessages(prev => [...prev, botMsg]);
      setIsLoading(false);
    }, 1500);
  };

  const handleRegenerate = (messageId, strategy) => {
    setRegenerationVariant(strategy);
    setMessages(prev =>
      prev.map(msg =>
        msg.id === messageId
          ? { 
              ...msg, 
              text: msg.text.replace(/\n\nI'll help/, `\n\n[Regenerated with "${regenerationStrategies.find(s => s.id === strategy)?.label}" approach]\n\nI'll help`),
              variant: strategy
            }
          : msg
      )
    );
  };

  const handleTemplateSelect = (templateId) => {
    const template = templates.find(t => t.id === templateId);
    if (template.locked && userRole === 'free') {
      alert('Premium content - Please upgrade your plan to access this template');
      return;
    }
    setSelectedTemplate(templateId === selectedTemplate ? null : templateId);
  };

  const handleUnlock = () => {
    setUserRole('premium');
    alert('✨ You have been upgraded to Premium! All templates unlocked.');
  };

  return (
    <div className="flex flex-col h-screen bg-gradient-to-br from-slate-950 via-slate-900 to-orange-950 text-slate-100">
      {/* Header */}
      <div className="bg-gradient-to-r from-slate-900 to-orange-900 border-b border-orange-800/30 p-4 flex justify-between items-center sticky top-0 z-20 shadow-lg">
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 bg-gradient-to-r from-orange-500 to-orange-600 rounded-lg flex items-center justify-center font-bold text-white shadow-lg">
            🧠
          </div>
          <div>
            <h1 className="text-white font-bold text-sm">BrainSAIT</h1>
            <p className="text-orange-300 text-xs">AI-Powered Learning Assistant</p>
          </div>
        </div>
        <div className="flex gap-2">
          <button
            onClick={() => setLanguage(language === 'en' ? 'ar' : 'en')}
            className="p-2 hover:bg-orange-600/30 rounded-lg transition text-orange-300 hover:text-orange-200"
            title={language === 'en' ? 'العربية' : 'English'}
          >
            <Globe size={20} />
          </button>
          {userRole === 'free' && (
            <button
              onClick={handleUnlock}
              className="px-3 py-2 bg-gradient-to-r from-orange-500 to-orange-600 hover:from-orange-600 hover:to-orange-700 rounded-lg text-white text-sm font-medium flex items-center gap-1 transition shadow-lg"
            >
              <Zap size={16} /> Upgrade
            </button>
          )}
          <button className="p-2 hover:bg-red-600/20 rounded-lg transition text-red-400 hover:text-red-300">
            <LogOut size={20} />
          </button>
        </div>
      </div>

      {/* Main Content */}
      <div className="flex flex-1 gap-4 p-4 overflow-hidden">
        {/* Chat Area */}
        <div className="flex-1 flex flex-col">
          {/* Messages */}
          <div className="flex-1 overflow-y-auto space-y-4 mb-4 pr-2 custom-scrollbar">
            {messages.map((msg) => (
              <div key={msg.id} className={`flex ${msg.sender === 'user' ? 'justify-end' : 'justify-start'}`}>
                <div
                  className={`max-w-xs lg:max-w-md xl:max-w-lg px-4 py-3 rounded-lg ${
                    msg.sender === 'user'
                      ? 'bg-gradient-to-r from-orange-600 to-orange-500 text-white rounded-br-none'
                      : 'bg-slate-800 text-slate-100 border border-slate-700 rounded-bl-none'
                  } shadow-lg`}
                >
                  <p className="text-sm leading-relaxed">{msg.text}</p>
                  
                  {msg.regenerable && (
                    <div className="mt-3 pt-3 border-t border-slate-600/30">
                      <p className="text-xs opacity-70 mb-2">Regenerate:</p>
                      <div className="flex flex-wrap gap-2">
                        {regenerationStrategies.map(strategy => (
                          <button
                            key={strategy.id}
                            onClick={() => handleRegenerate(msg.id, strategy.id)}
                            className="text-xs px-2 py-1 bg-slate-700/50 hover:bg-orange-600/50 rounded transition flex items-center gap-1"
                          >
                            {strategy.emoji} {strategy.label}
                          </button>
                        ))}
                      </div>
                    </div>
                  )}
                </div>
              </div>
            ))}
            {isLoading && (
              <div className="flex justify-start">
                <div className="bg-slate-800 border border-slate-700 px-4 py-3 rounded-lg rounded-bl-none">
                  <div className="flex gap-2">
                    <div className="w-2 h-2 bg-orange-500 rounded-full animate-bounce"></div>
                    <div className="w-2 h-2 bg-orange-500 rounded-full animate-bounce delay-100"></div>
                    <div className="w-2 h-2 bg-orange-500 rounded-full animate-bounce delay-200"></div>
                  </div>
                </div>
              </div>
            )}
          </div>

          {/* Input Area */}
          <div className="space-y-3">
            {/* Template Indicator */}
            {selectedTemplate && (
              <div className="text-xs bg-orange-900/30 border border-orange-600/30 rounded px-3 py-2 flex items-center justify-between">
                <span>📚 Context: {templates.find(t => t.id === selectedTemplate)?.title}</span>
                <button
                  onClick={() => setSelectedTemplate(null)}
                  className="text-orange-400 hover:text-orange-300 font-bold"
                >
                  ✕
                </button>
              </div>
            )}

            {/* Input */}
            <div className="flex gap-2">
              <input
                type="text"
                value={inputValue}
                onChange={(e) => setInputValue(e.target.value)}
                onKeyPress={(e) => e.key === 'Enter' && handleSendMessage()}
                placeholder={language === 'en' ? 'Ask me anything...' : 'اسأل أي شيء...'}
                className="flex-1 bg-slate-800 border border-slate-700 rounded-lg px-4 py-3 text-sm focus:outline-none focus:border-orange-600/50 focus:ring-1 focus:ring-orange-500/20 placeholder-slate-500 transition"
              />
              <button
                onClick={handleSendMessage}
                disabled={!inputValue.trim() || isLoading}
                className="bg-gradient-to-r from-orange-600 to-orange-500 hover:from-orange-700 hover:to-orange-600 disabled:from-slate-700 disabled:to-slate-600 text-white px-4 py-3 rounded-lg transition font-medium flex items-center gap-2 shadow-lg"
              >
                <Send size={18} />
              </button>
            </div>
          </div>
        </div>

        {/* Templates Sidebar */}
        {showTemplates && (
          <div className="w-64 bg-slate-800/50 border border-slate-700 rounded-lg p-4 flex flex-col overflow-hidden">
            <div className="flex items-center justify-between mb-4">
              <h3 className="font-bold text-sm text-orange-300">📚 Templates</h3>
              <button
                onClick={() => setShowTemplates(false)}
                className="text-slate-500 hover:text-slate-300"
              >
                ✕
              </button>
            </div>

            <div className="flex-1 overflow-y-auto space-y-2 custom-scrollbar">
              {templates.map(template => (
                <button
                  key={template.id}
                  onClick={() => handleTemplateSelect(template.id)}
                  className={`w-full text-left p-3 rounded-lg transition border ${
                    selectedTemplate === template.id
                      ? 'bg-orange-600/30 border-orange-500 ring-1 ring-orange-500/30'
                      : 'bg-slate-700/30 border-slate-600 hover:bg-slate-700/50'
                  } relative group`}
                >
                  <div className="flex items-start justify-between mb-1">
                    <span className="text-xl">{template.icon}</span>
                    {template.locked && (
                      <span className="text-xs bg-orange-600 text-white px-2 py-0.5 rounded">🔒</span>
                    )}
                  </div>
                  <p className="text-xs font-bold text-slate-100">{template.title}</p>
                  <p className="text-xs text-slate-400">{template.description}</p>
                  <p className="text-xs text-orange-400 mt-1">{template.price}</p>
                </button>
              ))}
            </div>

            {/* Role Badge */}
            <div className="mt-4 pt-4 border-t border-slate-700">
              <div className="text-xs text-slate-400 mb-2">Your Plan:</div>
              <div className="bg-slate-700/50 px-3 py-2 rounded text-sm font-medium text-slate-100 flex items-center justify-between">
                <span>{userRole === 'free' ? '🎓' : '⭐'} {userRole.toUpperCase()}</span>
                {userRole === 'free' && (
                  <Heart size={14} className="text-slate-500" />
                )}
              </div>
            </div>
          </div>
        )}

        {/* Toggle Sidebar */}
        {!showTemplates && (
          <button
            onClick={() => setShowTemplates(true)}
            className="w-12 h-12 bg-slate-800 border border-slate-700 rounded-lg flex items-center justify-center hover:bg-slate-700 transition text-orange-400"
            title="Show templates"
          >
            📚
          </button>
        )}
      </div>

      <style jsx>{`
        .custom-scrollbar::-webkit-scrollbar {
          width: 6px;
        }
        .custom-scrollbar::-webkit-scrollbar-track {
          background: rgba(51, 65, 85, 0.2);
          border-radius: 10px;
        }
        .custom-scrollbar::-webkit-scrollbar-thumb {
          background: rgba(234, 88, 12, 0.3);
          border-radius: 10px;
        }
        .custom-scrollbar::-webkit-scrollbar-thumb:hover {
          background: rgba(234, 88, 12, 0.5);
        }
        .delay-100 {
          animation-delay: 0.1s;
        }
        .delay-200 {
          animation-delay: 0.2s;
        }
      `}</style>
    </div>
  );
}