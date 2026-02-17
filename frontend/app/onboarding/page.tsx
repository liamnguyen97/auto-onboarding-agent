'use client';

import { useState, useRef, useEffect } from 'react';
import { ChatMessage } from '@/components/ChatMessage';
import { ProgressIndicator } from '@/components/ProgressIndicator';
import { OnboardingForm, FormFieldData } from '@/components/OnboardingForm';
import { uploadFile, streamChatResponse, AgentEvent } from '@/lib/api';

export default function OnboardingPage() {
  const [threadId] = useState(() => `thread-${Date.now()}`);
  const [uploadedFileId, setUploadedFileId] = useState<string | null>(null);
  const [uploadedFileName, setUploadedFileName] = useState<string | null>(null);
  const [messages, setMessages] = useState<Array<{ role: 'user' | 'agent'; content: string }>>([]);
  const [inputValue, setInputValue] = useState('');
  const [isProcessing, setIsProcessing] = useState(false);
  const [progress, setProgress] = useState<{ current: number; total: number } | null>(null);
  const [currentFieldLabel, setCurrentFieldLabel] = useState<string | null>(null);
  const [formFields, setFormFields] = useState<Record<string, FormFieldData>>({});
  const [conversationStage, setConversationStage] = useState<'idle' | 'collecting' | 'complete'>('idle');
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [submitSuccess, setSubmitSuccess] = useState(false);

  const chatContainerRef = useRef<HTMLDivElement>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (chatContainerRef.current) {
      chatContainerRef.current.scrollTop = chatContainerRef.current.scrollHeight;
    }
  }, [messages]);

  const handleFileUpload = async (event: React.ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    if (!file) return;

    try {
      setIsProcessing(true);
      const result = await uploadFile(file);
      setUploadedFileId(result.file_id);
      setUploadedFileName(result.filename);

      setMessages((prev) => [...prev, { role: 'user', content: `📎 Uploaded: ${result.filename}` }]);
      await processWithAgent('Xử lý file', result.file_id);
    } catch (error) {
      console.error('Upload failed:', error);
      alert('Failed to upload file');
    } finally {
      setIsProcessing(false);
    }
  };

  const processWithAgent = async (message: string, fileId?: string) => {
    setIsProcessing(true);
    try {
      for await (const event of streamChatResponse({ thread_id: threadId, message, file_id: fileId })) {
        handleAgentEvent(event);
      }
    } catch (error) {
      console.error('Chat failed:', error);
      setMessages((prev) => [...prev, { role: 'agent', content: '❌ Có lỗi xảy ra.' }]);
    } finally {
      setIsProcessing(false);
    }
  };

  const handleAgentEvent = (event: AgentEvent) => {
    switch (event.type) {
      case 'text':
        if (event.content) {
          setMessages((prev) => [...prev, { role: 'agent', content: event.content! }]);
        }
        break;
      case 'progress':
        if (event.current && event.total) {
          setProgress({ current: event.current, total: event.total });
          setCurrentFieldLabel(event.current_field || null);
          setConversationStage('collecting');
        }
        break;
      case 'form_field':
        if (event.field_name && event.field_label && event.field_value !== undefined) {
          setFormFields((prev) => ({
            ...prev,
            [event.field_name]: {
              name: event.field_name,
              label: event.field_label,
              value: event.field_value!,
              filled: true,
            },
          }));
        }
        break;
      case 'done':
        setConversationStage('complete');
        setProgress(null);
        break;
      case 'error':
        setMessages((prev) => [...prev, { role: 'agent', content: `❌ Error: ${event.message}` }]);
        break;
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!inputValue.trim() || isProcessing) return;

    const userMessage = inputValue.trim();
    setInputValue('');
    setMessages((prev) => [...prev, { role: 'user', content: userMessage }]);
    await processWithAgent(userMessage);
  };

  const handleReset = () => {
    setUploadedFileId(null);
    setUploadedFileName(null);
    setMessages([]);
    setInputValue('');
    setProgress(null);
    setCurrentFieldLabel(null);
    setFormFields({});
    setConversationStage('idle');
    setIsSubmitting(false);
    setSubmitSuccess(false);
  };

  const handleConfirmSubmit = async () => {
    setIsSubmitting(true);

    try {
      const response = await fetch(`http://localhost:8000/confirm-onboarding/${threadId}`, {
        method: 'POST',
      });

      if (!response.ok) {
        throw new Error('Submission failed');
      }

      const result = await response.json();

      setSubmitSuccess(true);
      setMessages((prev) => [
        ...prev,
        {
          role: 'agent',
          content: `🎉 **Onboarding Complete!**\n\nEmployee has been successfully onboarded to the system.\n\n✅ Employee ID: **${result.employee_id}**\n✅ Confirmation Code: **${result.confirmation_code}**\n✅ Submitted: ${result.submitted_at}\n\n**Process completed successfully!**`
        }
      ]);
    } catch (error) {
      console.error('Submit failed:', error);
      alert('Failed to submit onboarding');
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="h-screen bg-gradient-to-br from-blue-50 to-purple-50 p-4 overflow-hidden">
      <div className="h-full max-w-full mx-auto flex flex-col">
        <header className="mb-4 text-center flex-shrink-0">
          <h1 className="text-3xl font-bold text-gray-900 mb-1">🤖 AI Onboarding Assistant</h1>
          <p className="text-gray-600 text-sm">Multi-turn data collection with intelligent conversation</p>
        </header>

        <div className="grid grid-cols-10 gap-4 flex-1 overflow-hidden">
          <div className="col-span-7">
            <OnboardingForm fields={formFields} onConfirm={handleConfirmSubmit} />

            {submitSuccess && (
              <div className="mt-4 p-6 bg-gradient-to-r from-green-500 to-emerald-500 text-white rounded-lg shadow-xl animate-bounce">
                <div className="text-center">
                  <div className="text-5xl mb-3">✅</div>
                  <h3 className="text-2xl font-bold mb-2">Success!</h3>
                  <p className="text-lg">Employee has been onboarded successfully</p>
                </div>
              </div>
            )}
          </div>

          <div className="col-span-3 flex flex-col overflow-hidden h-full">
            {conversationStage === 'collecting' && progress && (
              <div className="mb-4 flex-shrink-0">
                <ProgressIndicator
                  current={progress.current}
                  total={progress.total}
                  currentFieldLabel={currentFieldLabel || undefined}
                />
              </div>
            )}

            <div className="flex-1 bg-white rounded-lg shadow-lg border-2 border-purple-200 flex flex-col overflow-hidden min-h-0">
              <div className="bg-gradient-to-r from-purple-500 to-blue-500 px-4 py-3 flex-shrink-0">
                <h2 className="text-lg font-semibold text-white flex items-center">
                  <span className="text-xl mr-2">💬</span>Chat Session
                </h2>
              </div>

              <div ref={chatContainerRef} className="flex-1 overflow-y-auto p-4 bg-gray-50 min-h-0">
                {messages.length === 0 ? (
                  <div className="h-full flex items-center justify-center text-gray-400 text-sm text-center">
                    <p>Upload a file below to start...</p>
                  </div>
                ) : (
                  messages.map((msg, index) => (
                    <ChatMessage key={index} role={msg.role} content={msg.content} />
                  ))
                )}

                {isProcessing && (
                  <div className="flex items-center gap-2 text-gray-500 text-sm">
                    <div className="animate-spin h-4 w-4 border-2 border-gray-500 border-t-transparent rounded-full"></div>
                    <span>Thinking...</span>
                  </div>
                )}
              </div>

              <div className="p-3 border-t-2 border-gray-200 flex-shrink-0">
                <input
                  ref={fileInputRef}
                  type="file"
                  accept=".txt"
                  onChange={handleFileUpload}
                  disabled={isProcessing}
                  className="hidden"
                />

                {uploadedFileName && (
                  <div className="mb-2 px-3 py-2 bg-green-50 border-2 border-green-400 rounded-lg">
                    <p className="text-xs text-green-800 truncate">✅ {uploadedFileName}</p>
                  </div>
                )}

                <form onSubmit={handleSubmit} className="flex gap-2">
                  <input
                    type="text"
                    value={inputValue}
                    onChange={(e) => setInputValue(e.target.value)}
                    disabled={isProcessing || conversationStage === 'idle'}
                    placeholder={conversationStage === 'idle' ? 'Upload file first...' : 'Type answer...'}
                    className="flex-1 px-3 py-2 border-2 border-gray-300 rounded-lg focus:outline-none focus:border-blue-500 disabled:bg-gray-100 text-sm"
                  />

                  <button
                    type="button"
                    onClick={() => fileInputRef.current?.click()}
                    disabled={isProcessing}
                    className="px-3 py-2 bg-blue-500 text-white rounded-lg hover:bg-blue-600 disabled:bg-gray-300 transition-colors"
                    title="Upload file"
                  >
                    <span className="text-lg">📎</span>
                  </button>

                  <button
                    type="submit"
                    disabled={isProcessing || !inputValue.trim() || conversationStage === 'idle'}
                    className="px-3 py-2 bg-purple-500 text-white rounded-lg hover:bg-purple-600 disabled:bg-gray-300 transition-colors"
                    title="Send message"
                  >
                    <span className="text-lg">📤</span>
                  </button>

                  {conversationStage !== 'idle' && (
                    <button
                      type="button"
                      onClick={handleReset}
                      className="px-3 py-2 bg-gray-200 text-gray-700 rounded-lg hover:bg-gray-300 transition-colors"
                      title="Reset"
                    >
                      <span className="text-lg">🔄</span>
                    </button>
                  )}
                </form>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
