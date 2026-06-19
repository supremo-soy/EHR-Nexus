import React, { useState, useEffect, useRef } from 'react';
import { collection, onSnapshot, addDoc, query, orderBy, serverTimestamp, where } from 'firebase/firestore';
import { db } from '../lib/firebase';
import { useAuth } from '../context/AuthContext';
import { Send, UserCircle, Search, Clock, Info } from 'lucide-react';
import { FrontendAPI } from '../services/api';

export default function Messages() {
  const { currentUser, userRole } = useAuth();
  const [messages, setMessages] = useState([]);
  const [newMessage, setNewMessage] = useState('');
  const [contacts, setContacts] = useState([]);
  const [activeChat, setActiveChat] = useState(null);
  const [loadingContacts, setLoadingContacts] = useState(true);
  
  const messagesEndRef = useRef(null);

  // 1. Fetch appointments and build allowed contacts list
  useEffect(() => {
    if (!currentUser) return;
    
    let isMounted = true;
    
    const fetchContacts = async () => {
      setLoadingContacts(true);
      try {
        const appointments = await FrontendAPI.getAppointments();
        
        // Use a Map to keep unique contacts
        const contactMap = new Map();
        
        if (userRole === 'Patient') {
          // Patient can message doctors they've had appointments with
          const myAppts = appointments.filter(a => a.patientId === currentUser.uid || a.patientEmail === currentUser.email);
          myAppts.forEach(apt => {
            if (apt.doctorId && apt.doctorName) {
              contactMap.set(apt.doctorId, {
                id: apt.doctorId,
                name: apt.doctorName,
                role: 'Doctor'
              });
            }
          });
        } else {
          // Doctors/Staff can message patients they've had appointments with
          const myAppts = appointments.filter(a => a.doctorId === currentUser.uid || !a.doctorId); 
          // Note: allowing all patients if no doctorId for backward compatibility
          myAppts.forEach(apt => {
            if (apt.patientId && apt.patientName) {
              contactMap.set(apt.patientId, {
                id: apt.patientId,
                name: apt.patientName,
                role: 'Patient'
              });
            }
          });
        }
        
        if (isMounted) {
          setContacts(Array.from(contactMap.values()));
          setLoadingContacts(false);
        }
      } catch (error) {
        console.error("Failed to load contacts:", error);
        if (isMounted) setLoadingContacts(false);
      }
    };
    
    fetchContacts();
    return () => { isMounted = false; };
  }, [currentUser, userRole]);

  // 2. Listen to messages for the active chat
  useEffect(() => {
    if (!activeChat || !currentUser) {
      setMessages([]);
      return;
    }

    // Deterministic chat ID based on sorting UIDs alphabetically
    const chatId = [currentUser.uid, activeChat.id].sort().join('_');

    const q = query(
      collection(db, 'messages'), 
      where('chatId', '==', chatId),
      orderBy('createdAt', 'asc')
    );
    
    const unsubscribe = onSnapshot(q, (snapshot) => {
      const data = snapshot.docs.map(doc => ({ id: doc.id, ...doc.data() }));
      setMessages(data);
      setTimeout(() => {
        messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
      }, 100);
    });

    return () => unsubscribe();
  }, [activeChat, currentUser]);

  const handleSendMessage = async (e) => {
    e.preventDefault();
    if (!newMessage.trim() || !currentUser || !activeChat) return;

    const chatId = [currentUser.uid, activeChat.id].sort().join('_');

    try {
      await addDoc(collection(db, 'messages'), {
        chatId: chatId,
        text: newMessage,
        sender: currentUser.displayName || currentUser.email.split('@')[0],
        senderId: currentUser.uid,
        receiverId: activeChat.id,
        createdAt: serverTimestamp()
      });
      setNewMessage('');
    } catch (err) {
      console.error('Error sending message:', err);
    }
  };

  return (
    <div className="flex h-[calc(100vh-8rem)] bg-white rounded-2xl shadow-sm border border-slate-100 overflow-hidden animate-in fade-in duration-500">
      
      {/* Contacts Sidebar */}
      <div className="w-80 border-r border-slate-100 flex flex-col bg-slate-50/50">
        <div className="p-4 border-b border-slate-100 bg-white">
          <h2 className="text-lg font-bold text-slate-800">Messages</h2>
          <div className="mt-4 relative">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" size={16} />
            <input 
              type="text"
              placeholder="Search contacts..."
              className="w-full pl-9 pr-3 py-2 bg-slate-50 border border-slate-200 rounded-lg text-sm focus:outline-none focus:border-blue-500"
            />
          </div>
        </div>
        
        <div className="flex-1 overflow-y-auto">
          {loadingContacts ? (
            <div className="p-8 text-center text-slate-500 text-sm">Loading contacts...</div>
          ) : contacts.length === 0 ? (
            <div className="p-8 text-center flex flex-col items-center justify-center text-slate-500">
              <Info className="mb-2 text-slate-300" size={24} />
              <p className="text-sm">No contacts available.</p>
              <p className="text-xs mt-1 text-slate-400">
                {userRole === 'Patient' 
                  ? 'You can only message doctors you have scheduled an appointment with.'
                  : 'You will see patients here once they schedule an appointment with you.'}
              </p>
            </div>
          ) : (
            <div className="divide-y divide-slate-100">
              {contacts.map(contact => (
                <button
                  key={contact.id}
                  onClick={() => setActiveChat(contact)}
                  className={`w-full p-4 flex items-center gap-3 text-left transition-colors ${
                    activeChat?.id === contact.id ? 'bg-blue-50 border-l-4 border-blue-600' : 'hover:bg-white border-l-4 border-transparent'
                  }`}
                >
                  <div className="w-10 h-10 rounded-full bg-slate-200 flex items-center justify-center text-slate-500 shrink-0">
                    <UserCircle size={24} />
                  </div>
                  <div className="flex-1 min-w-0">
                    <p className="text-sm font-bold text-slate-800 truncate">{contact.name}</p>
                    <p className="text-xs text-slate-500 truncate">{contact.role}</p>
                  </div>
                </button>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Chat Area */}
      <div className="flex-1 flex flex-col bg-white relative">
        {activeChat ? (
          <>
            {/* Chat Header */}
            <div className="p-4 border-b border-slate-100 flex items-center gap-3 bg-white">
              <div className="w-10 h-10 rounded-full bg-blue-100 flex items-center justify-center text-blue-600">
                <UserCircle size={24} />
              </div>
              <div>
                <h3 className="font-bold text-slate-800">{activeChat.name}</h3>
                <p className="text-xs text-slate-500">{activeChat.role}</p>
              </div>
            </div>

            {/* Messages Stream */}
            <div className="flex-1 p-6 overflow-y-auto space-y-4 bg-slate-50/30">
              {messages.length === 0 ? (
                <div className="h-full flex flex-col items-center justify-center text-slate-400">
                  <div className="w-16 h-16 rounded-full bg-slate-100 flex items-center justify-center mb-4">
                    <Clock size={24} className="text-slate-300" />
                  </div>
                  <p className="font-medium text-slate-600">No messages yet</p>
                  <p className="text-sm mt-1">Start the conversation with {activeChat.name}</p>
                </div>
              ) : (
                messages.map((msg) => {
                  const isMe = msg.senderId === currentUser?.uid;
                  return (
                    <div key={msg.id} className={`flex ${isMe ? 'justify-end' : 'justify-start'}`}>
                      <div className={`max-w-[70%] flex gap-3 ${isMe ? 'flex-row-reverse' : 'flex-row'}`}>
                        <div className="w-8 h-8 rounded-full bg-slate-200 flex items-center justify-center flex-shrink-0 text-slate-500">
                          {msg.sender.charAt(0).toUpperCase()}
                        </div>
                        <div>
                          <div className={`px-4 py-2 rounded-2xl ${
                            isMe 
                              ? 'bg-blue-600 text-white rounded-tr-sm shadow-sm' 
                              : 'bg-white border border-slate-200 text-slate-800 rounded-tl-sm shadow-sm'
                          }`}>
                            <p className="text-sm whitespace-pre-wrap">{msg.text}</p>
                          </div>
                          <p className={`text-xs text-slate-400 mt-1 ${isMe ? 'text-right' : 'text-left'}`}>
                            {msg.createdAt?.toDate ? msg.createdAt.toDate().toLocaleTimeString([], {hour: '2-digit', minute:'2-digit'}) : 'Sending...'}
                          </p>
                        </div>
                      </div>
                    </div>
                  );
                })
              )}
              <div ref={messagesEndRef} />
            </div>

            {/* Input Area */}
            <div className="p-4 bg-white border-t border-slate-100">
              <form onSubmit={handleSendMessage} className="flex gap-2">
                <input
                  type="text"
                  value={newMessage}
                  onChange={(e) => setNewMessage(e.target.value)}
                  placeholder={`Message ${activeChat.name}...`}
                  className="flex-1 px-4 py-3 bg-slate-50 border border-slate-200 rounded-xl outline-none focus:border-blue-500 focus:bg-white transition-all shadow-sm"
                />
                <button 
                  type="submit"
                  disabled={!newMessage.trim()}
                  className="px-6 py-3 bg-blue-600 text-white font-bold rounded-xl hover:bg-blue-700 disabled:opacity-50 disabled:cursor-not-allowed transition-colors shadow-sm flex items-center justify-center"
                >
                  <Send size={18} className="mr-2" /> Send
                </button>
              </form>
            </div>
          </>
        ) : (
          <div className="h-full flex flex-col items-center justify-center text-slate-400 bg-slate-50/50">
            <div className="w-20 h-20 rounded-full bg-white shadow-sm border border-slate-100 flex items-center justify-center mb-6">
              <Send size={32} className="text-slate-300" />
            </div>
            <h3 className="text-xl font-bold text-slate-600 mb-2">Your Messages</h3>
            <p className="max-w-xs text-center text-slate-500">
              Select a contact from the sidebar to start a secure conversation.
            </p>
          </div>
        )}
      </div>
    </div>
  );
}
