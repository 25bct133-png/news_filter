import tkinter as tk
from tkinter import ttk, scrolledtext, messagebox, simpledialog
import urllib.request
import xml.etree.ElementTree as ET
import threading
import random
import datetime

POSITIVE_WORDS = {
    "good", "great", "positive", "success", "win", "growth", "gain", "benefit", "improve", "up"
}
NEGATIVE_WORDS = {
    "bad", "poor", "negative", "loss", "fail", "decline", "drop", "risk", "down", "problem"
}

DEFAULT_RSS_FEEDS = {
    "BBC World": "http://feeds.bbci.co.uk/news/world/rss.xml",
    "Reuters Top News": "http://feeds.reuters.com/reuters/topNews",
    "CNN Top Stories": "http://rss.cnn.com/rss/edition.rss",
    "NY Times World": "https://rss.nytimes.com/services/xml/rss/nyt/World.xml",
    "Al Jazeera English": "https://www.aljazeera.com/xml/rss/all.xml",
    "The Guardian World": "https://www.theguardian.com/world/rss"
}

class NewsArticle:
    def __init__(self, title, summary, link, pub_date):
        self.title = title
        self.summary = summary
        self.link = link
        self.pub_date = pub_date
        self.sentiment = self.analyze_sentiment()

    def analyze_sentiment(self):
        text = f"{self.title} {self.summary}".lower()
        pos_score = sum(text.count(word) for word in POSITIVE_WORDS)
        neg_score = sum(text.count(word) for word in NEGATIVE_WORDS)

        if pos_score > neg_score:
            return "Positive"
        elif neg_score > pos_score:
            return "Negative"
        else:
            return "Neutral"

    def formatted_date(self):
        if self.pub_date:
            try:
                dt = datetime.datetime.strptime(self.pub_date, "%a, %d %b %Y %H:%M:%S %Z")
                return dt.strftime("%Y-%m-%d %H:%M")
            except Exception:
                try:
                    dt = datetime.datetime.strptime(self.pub_date, "%a, %d %b %Y %H:%M:%S")
                    return dt.strftime("%Y-%m-%d %H:%M")
                except Exception:
                    return self.pub_date
        return "N/A"

class NewsApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Smart News & Trends Tracker")
        self.root.geometry("1000x700")
        self.root.configure(bg="#f0f4f8")

        self.rss_feeds = DEFAULT_RSS_FEEDS.copy()

        self.articles = []
        self.filtered_articles = []

        self.build_gui()

        initial_feed = random.choice(list(self.rss_feeds.keys()))
        self.feed_var.set(initial_feed)
        self.load_news_thread()

    def build_gui(self):
        title_lbl = tk.Label(self.root, text="Smart News & Trends Tracker",
                             font=("Segoe UI", 24, "bold"), bg="#f0f4f8", fg="#1a1a1a")
        title_lbl.pack(pady=15)

        control_frame = tk.Frame(self.root, bg="#f0f4f8")
        control_frame.pack(fill=tk.X, padx=20)

        tk.Label(control_frame, text="Select Feed:", bg="#f0f4f8", font=("Segoe UI", 12)).grid(row=0, column=0, sticky="w")
        self.feed_var = tk.StringVar(value="")
        self.feed_menu = ttk.Combobox(control_frame, textvariable=self.feed_var,
                                      values=list(self.rss_feeds.keys()), state="readonly",
                                      font=("Segoe UI", 11), width=25)
        self.feed_menu.grid(row=0, column=1, padx=10, pady=8, sticky="w")

        add_feed_btn = ttk.Button(control_frame, text="Add Custom Feed", command=self.add_custom_feed)
        add_feed_btn.grid(row=0, column=2, padx=10)

        tk.Label(control_frame, text="Search Keywords (space separated):", bg="#f0f4f8", font=("Segoe UI", 12)).grid(row=1, column=0, sticky="w", pady=5)
        self.search_var = tk.StringVar()
        search_entry = ttk.Entry(control_frame, textvariable=self.search_var,
                                 font=("Segoe UI", 11), width=60)
        search_entry.grid(row=1, column=1, columnspan=2, sticky="w", pady=5)
        search_entry.bind("<Return>", lambda e: self.filter_news())

        sentiment_frame = tk.Frame(control_frame, bg="#f0f4f8")
        sentiment_frame.grid(row=0, column=3, rowspan=2, padx=15)

        tk.Label(sentiment_frame, text="Sentiment:", bg="#f0f4f8", font=("Segoe UI", 12)).pack(anchor="w", pady=(0,5))

        self.sentiment_var = tk.StringVar(value="All")
        for s in ["All", "Positive", "Negative", "Neutral"]:
            rb = ttk.Radiobutton(sentiment_frame, text=s, variable=self.sentiment_var, value=s,
                                 command=self.filter_news)
            rb.pack(anchor="w")

        btn_frame = tk.Frame(self.root, bg="#f0f4f8")
        btn_frame.pack(fill=tk.X, padx=20, pady=10)

        refresh_btn = ttk.Button(btn_frame, text="Refresh News", command=self.load_news_thread)
        refresh_btn.pack(side=tk.LEFT)

        clear_btn = ttk.Button(btn_frame, text="Clear Search", command=self.clear_search)
        clear_btn.pack(side=tk.LEFT, padx=10)

        columns = ("Published At", "Sentiment", "Title", "Summary")
        self.tree = ttk.Treeview(self.root, columns=columns, show="headings", height=20)
        self.tree.heading("Published At", text="Published At")
        self.tree.heading("Sentiment", text="Sentiment")
        self.tree.heading("Title", text="Title")
        self.tree.heading("Summary", text="Summary")
        self.tree.column("Published At", width=130, anchor="center")
        self.tree.column("Sentiment", width=90, anchor="center")
        self.tree.column("Title", width=420)
        self.tree.column("Summary", width=350)
        self.tree.pack(fill=tk.BOTH, expand=True, padx=20, pady=10)
        self.tree.bind("<<TreeviewSelect>>", self.show_article_details)

        self.detail_text = scrolledtext.ScrolledText(self.root, height=10, font=("Segoe UI", 11), wrap=tk.WORD)
        self.detail_text.pack(fill=tk.X, padx=20, pady=(0, 15))
        self.detail_text.config(state=tk.DISABLED)

        self.status_var = tk.StringVar(value="Ready")
        status_lbl = tk.Label(self.root, textvariable=self.status_var, anchor="w",
                              bg="#d9e2ec", font=("Segoe UI", 10), relief=tk.SUNKEN)
        status_lbl.pack(fill=tk.X, side=tk.BOTTOM)

    def add_custom_feed(self):
        url = simpledialog.askstring("Add RSS Feed", "Enter RSS Feed URL:", parent=self.root)
        if url:
            if not url.lower().startswith("http"):
                messagebox.showwarning("Invalid URL", "Please enter a valid URL starting with http or https.")
                return
            name = simpledialog.askstring("Feed Name", "Enter a name for this feed:", parent=self.root)
            if not name:
                name = url
            if name in self.rss_feeds:
                messagebox.showinfo("Feed Exists", f"A feed with the name '{name}' already exists.")
                return
            self.rss_feeds[name] = url
            self.feed_menu['values'] = list(self.rss_feeds.keys())
            self.feed_var.set(name)
            self.load_news_thread()

    def clear_search(self):
        self.search_var.set("")
        self.sentiment_var.set("All")
        self.filter_news()

    def load_news_thread(self):
        threading.Thread(target=self.load_news, daemon=True).start()

    def load_news(self):
        self.set_status("Fetching news...")
        feed_name = self.feed_var.get()
        feed_url = self.rss_feeds.get(feed_name)
        if not feed_url:
            self.set_status("Feed URL not found.")
            return

        try:
            with urllib.request.urlopen(feed_url, timeout=15) as response:
                data = response.read()

            root = ET.fromstring(data)
            channel = root.find("channel")
            if channel is None:
                items = root.findall(".//item")
            else:
                items = channel.findall("item")

            self.articles.clear()
            for item in items:
                title = item.find("title").text if item.find("title") is not None else ""
                description = item.find("description").text if item.find("description") is not None else ""
                link = item.find("link").text if item.find("link") is not None else ""
                pub_date = item.find("pubDate").text if item.find("pubDate") is not None else ""
                article = NewsArticle(title.strip(), description.strip(), link.strip(), pub_date.strip())
                self.articles.append(article)

            self.set_status(f"Fetched {len(self.articles)} articles from '{feed_name}'")
            self.filter_news()

        except Exception as e:
            self.set_status("Failed to fetch news.")
            messagebox.showerror("Error", f"Could not fetch news:\n{e}")

    def filter_news(self):
        keywords = self.search_var.get().strip().lower().split()
        sentiment_filter = self.sentiment_var.get()

        self.tree.delete(*self.tree.get_children())
        self.filtered_articles.clear()

        for article in self.articles:
            if sentiment_filter != "All" and article.sentiment != sentiment_filter:
                continue

            text = f"{article.title} {article.summary}".lower()
            if keywords and not all(k in text for k in keywords):
                continue

            self.filtered_articles.append(article)
            self.tree.insert("", "end", values=(
                article.formatted_date(),
                article.sentiment,
                article.title,
                article.summary
            ))

        self.set_status(f"{len(self.filtered_articles)} articles match the filter.")

        self.detail_text.config(state=tk.NORMAL)
        self.detail_text.delete(1.0, tk.END)
        self.detail_text.config(state=tk.DISABLED)

    def show_article_details(self, event):
        selected = self.tree.selection()
        if not selected:
            return
        index = self.tree.index(selected[0])
        if index >= len(self.filtered_articles):
            return
        article = self.filtered_articles[index]

        content = f"Title:\n{article.title}\n\n"
        content += f"Published At:\n{article.formatted_date()}\n\n"
        content += f"Summary:\n{article.summary}\n\n"
        content += f"Link:\n{article.link}\n\n"
        content += f"Sentiment:\n{article.sentiment}"

        self.detail_text.config(state=tk.NORMAL)
        self.detail_text.delete(1.0, tk.END)
        self.detail_text.insert(tk.END, content)
        self.detail_text.config(state=tk.DISABLED)

    def set_status(self, msg):
        self.status_var.set(msg)

def main():
    root = tk.Tk()
    app = NewsApp(root)
    root.mainloop()

if __name__ == "__main__":
    main()
