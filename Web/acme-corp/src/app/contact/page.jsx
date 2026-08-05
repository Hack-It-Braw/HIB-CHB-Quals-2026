export default function ContactPage() {
  return (
    <div className="flex-1 max-w-2xl mx-auto w-full p-8 font-sans">
      <h1 className="text-3xl font-bold text-gray-900 dark:text-white mb-2">Contact Us</h1>
      <p className="text-gray-500 dark:text-gray-400 mb-8">Get in touch with our team for inquiries.</p>
      
      <form className="bg-white dark:bg-black p-8 rounded-xl shadow-sm border border-gray-100 dark:border-zinc-800 flex flex-col gap-5">
        <div>
          <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1">Name</label>
          <input type="text" className="w-full px-4 py-2 border rounded-md dark:bg-zinc-800 dark:border-zinc-700 focus:outline-none focus:ring-2 focus:ring-blue-500" placeholder="John Doe" disabled />
        </div>
        <div>
          <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1">Email</label>
          <input type="email" className="w-full px-4 py-2 border rounded-md dark:bg-zinc-800 dark:border-zinc-700 focus:outline-none focus:ring-2 focus:ring-blue-500" placeholder="john@example.com" disabled />
        </div>
        <div>
          <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1">Message</label>
          <textarea className="w-full px-4 py-2 border rounded-md dark:bg-zinc-800 dark:border-zinc-700 focus:outline-none focus:ring-2 focus:ring-blue-500 min-h-[120px]" placeholder="How can we help you?" disabled></textarea>
        </div>
        <button type="button" disabled className="w-full py-2.5 px-4 bg-gray-300 text-gray-500 font-medium rounded-md cursor-not-allowed">
          Send Message (Currently Offline)
        </button>
      </form>
    </div>
  );
}
