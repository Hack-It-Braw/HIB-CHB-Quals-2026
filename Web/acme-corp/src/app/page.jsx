export default function Home() {
  return (
    <div className="flex flex-col flex-1 items-center justify-center min-h-screen bg-gray-50 dark:bg-zinc-900 font-sans">
      <main className="w-full max-w-md p-8 bg-white dark:bg-black shadow-lg rounded-xl border border-gray-100 dark:border-zinc-800">
        <div className="flex justify-center mb-6">
          <div className="h-12 w-12 bg-blue-600 rounded-full flex items-center justify-center">
            <span className="text-white font-bold text-xl">ACME</span>
          </div>
        </div>
        <h1 className="text-2xl font-bold text-center mb-2 text-gray-800 dark:text-gray-100">
          Employee Portal
        </h1>
        <p className="text-sm text-gray-500 dark:text-gray-400 mb-8 text-center">
          Sign in to access the internal dashboard.
        </p>
        <form className="flex flex-col gap-5">
          <div>
            <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1">
              Email Address
            </label>
            <input
              type="text"
              name="username"
              className="w-full px-4 py-2 border rounded-md dark:bg-zinc-800 dark:border-zinc-700 focus:outline-none focus:ring-2 focus:ring-blue-500 transition-colors"
              placeholder="employee@acme.corp"
              disabled
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1">
              Password
            </label>
            <input
              type="password"
              name="password"
              className="w-full px-4 py-2 border rounded-md dark:bg-zinc-800 dark:border-zinc-700 focus:outline-none focus:ring-2 focus:ring-blue-500 transition-colors"
              placeholder="••••••••"
              disabled
            />
          </div>
          <button
            type="button"
            className="w-full py-2.5 px-4 mt-2 bg-blue-600 hover:bg-blue-700 text-white font-medium rounded-md transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
            disabled
          >
            Sign In (System Maintenance)
          </button>
        </form>
        <div className="mt-8 pt-6 border-t border-gray-100 dark:border-zinc-800 flex justify-between items-center text-xs text-gray-400">
          <span>&copy; 2026 Acme Corp.</span>
          <span>v2.1.4 build-882</span>
        </div>
      </main>
    </div>
  );
}
