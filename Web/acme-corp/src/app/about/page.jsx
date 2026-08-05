export default function AboutPage() {
  return (
    <div className="flex-1 max-w-4xl mx-auto w-full p-8 font-sans">
      <h1 className="text-3xl font-bold text-gray-900 dark:text-white mb-6">About ACME Corp</h1>
      <div className="bg-white dark:bg-black p-8 rounded-xl shadow-sm border border-gray-100 dark:border-zinc-800">
        <p className="text-gray-600 dark:text-gray-300 mb-4 leading-relaxed">
          Founded in 2026, ACME Corp is a global leader in innovative solutions and digital transformation. 
          We specialize in providing cutting-edge infrastructure and strategic consultation for enterprises worldwide.
        </p>
        <p className="text-gray-600 dark:text-gray-300 leading-relaxed">
          Our mission is to build robust, scalable, and secure systems that empower businesses to thrive in 
          the digital age. With a team of world-class engineers and visionaries, we continue to push the 
          boundaries of what's possible.
        </p>
        
        <h2 className="text-xl font-semibold text-gray-800 dark:text-gray-200 mt-8 mb-4">Our Values</h2>
        <ul className="list-disc pl-5 text-gray-600 dark:text-gray-300 space-y-2">
          <li>Innovation first</li>
          <li>Uncompromising security</li>
          <li>Global collaboration</li>
          <li>Continuous growth</li>
        </ul>
      </div>
    </div>
  );
}
