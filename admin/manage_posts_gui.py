
import os
import sys
import smtplib
import tkinter as tk

from datetime import date, datetime
from email.message import EmailMessage
from tkinter import messagebox
from dotenv import load_dotenv

import customtkinter as ctk
import firebase_admin
from firebase_admin import credentials, firestore


# ============================================================
# CONFIGURATION
# ============================================================

APP_TITLE = "Catholic Discovery — Posts Manager"
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

SERVICE_FILE = os.path.join(BASE_DIR, "service.json")
ENV_FILE = os.path.join(BASE_DIR, ".env")

COLLECTION_NAME = "posts"
SUBSCRIBERS_COLLECTION = "subscribers"

load_dotenv(ENV_FILE)

SMTP_HOST = os.getenv("SMTP_HOST", "smtp.gmail.com")

SMTP_EMAIL = os.getenv("SMTP_EMAIL", "")
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "")

try:
    SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
except ValueError:
    SMTP_PORT = 587


# ============================================================
# FIREBASE CONNECTION
# ============================================================

def connect_firebase():
    if not os.path.isfile(SERVICE_FILE):
        messagebox.showerror(
            "Firebase Key Missing",
            "service.json was not found.\n\n"
            f"Expected location:\n{SERVICE_FILE}"
        )
        raise SystemExit(1)

    try:
        if not firebase_admin._apps:
            cred = credentials.Certificate(SERVICE_FILE)
            firebase_admin.initialize_app(cred)

        return firestore.client()

    except Exception as error:
        messagebox.showerror(
            "Firebase Connection Error",
            f"Could not connect to Firebase.\n\n{error}"
        )
        raise SystemExit(1)


db = connect_firebase()


# ============================================================
# APPEARANCE
# ============================================================

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")


# ============================================================
# MAIN APPLICATION
# ============================================================

class PostsManager(ctk.CTk):

    def __init__(self):
        super().__init__()

        self.title(APP_TITLE)
        self.geometry("1250x800")
        self.minsize(1050, 680)

        self.selected_post_id = None
        self.posts = []
        self.subscribers = []
        self.subscriber_checkboxes = {}

        self.protocol("WM_DELETE_WINDOW", self.destroy)

        self.build_ui()
        self.load_posts()

    # ========================================================
    # MAIN TABS
    # ========================================================

    def build_ui(self):
        self.tabs = ctk.CTkTabview(self)
        self.tabs.pack(
            fill="both",
            expand=True,
            padx=12,
            pady=12
        )

        posts_tab = self.tabs.add("Posts Manager")
        email_tab = self.tabs.add("Email Subscribers")

        self.build_posts_tab(posts_tab)
        self.build_email_tab(email_tab)

    # ========================================================
    # POSTS TAB
    # ========================================================

    def build_posts_tab(self, parent):
        header = ctk.CTkFrame(
            parent,
            corner_radius=10,
            height=70
        )
        header.pack(
            fill="x",
            padx=5,
            pady=(5, 12)
        )
        header.pack_propagate(False)

        ctk.CTkLabel(
            header,
            text="✝  Catholic Discovery",
            font=ctk.CTkFont(size=25, weight="bold")
        ).pack(side="left", padx=20)

        ctk.CTkLabel(
            header,
            text="Posts Manager",
            font=ctk.CTkFont(size=15)
        ).pack(side="left", padx=5)

        main = ctk.CTkFrame(
            parent,
            fg_color="transparent"
        )
        main.pack(
            fill="both",
            expand=True,
            padx=5,
            pady=(0, 8)
        )

        main.grid_columnconfigure(0, weight=1)
        main.grid_columnconfigure(1, weight=2)
        main.grid_rowconfigure(0, weight=1)

        # LEFT: POSTS LIST

        left = ctk.CTkFrame(main, corner_radius=12)
        left.grid(
            row=0,
            column=0,
            sticky="nsew",
            padx=(0, 8)
        )

        left.grid_columnconfigure(0, weight=1)
        left.grid_rowconfigure(2, weight=1)

        ctk.CTkLabel(
            left,
            text="Latest Posts",
            font=ctk.CTkFont(size=20, weight="bold")
        ).grid(
            row=0,
            column=0,
            sticky="w",
            padx=18,
            pady=(18, 5)
        )

        self.count_label = ctk.CTkLabel(
            left,
            text="0 posts",
            text_color="gray"
        )
        self.count_label.grid(
            row=1,
            column=0,
            sticky="w",
            padx=18,
            pady=(0, 10)
        )

        self.posts_frame = ctk.CTkScrollableFrame(
            left,
            corner_radius=8
        )
        self.posts_frame.grid(
            row=2,
            column=0,
            sticky="nsew",
            padx=10,
            pady=(0, 10)
        )

        ctk.CTkButton(
            left,
            text="Reload from Firebase",
            command=self.load_posts,
            height=40
        ).grid(
            row=3,
            column=0,
            sticky="ew",
            padx=15,
            pady=(5, 15)
        )

        # RIGHT: POST EDITOR

        right = ctk.CTkFrame(main, corner_radius=12)
        right.grid(
            row=0,
            column=1,
            sticky="nsew",
            padx=(8, 0)
        )

        right.grid_columnconfigure(0, weight=1)
        right.grid_rowconfigure(8, weight=1)

        ctk.CTkLabel(
            right,
            text="Post Editor",
            font=ctk.CTkFont(size=20, weight="bold")
        ).grid(
            row=0,
            column=0,
            sticky="w",
            padx=20,
            pady=(14, 8)
        )

        # TITLE

        ctk.CTkLabel(
            right,
            text="Title"
        ).grid(
            row=1,
            column=0,
            sticky="w",
            padx=20
        )

        self.title_entry = ctk.CTkEntry(
            right,
            placeholder_text="Enter post title...",
            height=36
        )
        self.title_entry.grid(
            row=2,
            column=0,
            sticky="ew",
            padx=20,
            pady=(4, 8)
        )

        # DATE

        ctk.CTkLabel(
            right,
            text="Date (YYYY-MM-DD)"
        ).grid(
            row=3,
            column=0,
            sticky="w",
            padx=20
        )

        self.date_entry = ctk.CTkEntry(
            right,
            height=36
        )
        self.date_entry.grid(
            row=4,
            column=0,
            sticky="ew",
            padx=20,
            pady=(4, 8)
        )
        self.date_entry.insert(0, date.today().isoformat())

        # PUBLISHING STATUS

        ctk.CTkLabel(
            right,
            text="Publishing Status"
        ).grid(
            row=5,
            column=0,
            sticky="w",
            padx=20
        )

        self.status_menu = ctk.CTkOptionMenu(
            right,
            values=["published", "draft"],
            height=34
        )
        self.status_menu.grid(
            row=6,
            column=0,
            sticky="ew",
            padx=20,
            pady=(4, 8)
        )
        self.status_menu.set("published")

        # BODY

        ctk.CTkLabel(
            right,
            text="Post Body"
        ).grid(
            row=7,
            column=0,
            sticky="w",
            padx=20
        )

        self.body_text = ctk.CTkTextbox(
            right,
            corner_radius=8,
            wrap="word"
        )
        self.body_text.grid(
            row=8,
            column=0,
            sticky="nsew",
            padx=20,
            pady=(4, 10)
        )

        # BUTTONS

        buttons = ctk.CTkFrame(
            right,
            fg_color="transparent"
        )
        buttons.grid(
            row=9,
            column=0,
            sticky="ew",
            padx=16,
            pady=(0, 12)
        )

        for column in range(4):
            buttons.grid_columnconfigure(column, weight=1)

        ctk.CTkButton(
            buttons,
            text="＋ New",
            command=self.clear_editor
        ).grid(
            row=0,
            column=0,
            sticky="ew",
            padx=3
        )

        ctk.CTkButton(
            buttons,
            text="＋ Add",
            command=self.add_post
        ).grid(
            row=0,
            column=1,
            sticky="ew",
            padx=3
        )

        ctk.CTkButton(
            buttons,
            text="✎ Update",
            command=self.update_post
        ).grid(
            row=0,
            column=2,
            sticky="ew",
            padx=3
        )

        ctk.CTkButton(
            buttons,
            text="Delete",
            command=self.delete_post,
            fg_color="#8b2020",
            hover_color="#b52a2a"
        ).grid(
            row=0,
            column=3,
            sticky="ew",
            padx=3
        )

        self.status_label = ctk.CTkLabel(
            parent,
            text="Ready",
            anchor="w",
            text_color="gray"
        )
        self.status_label.pack(
            fill="x",
            padx=10,
            pady=(0, 5)
        )

    # ========================================================
    # LOAD POSTS
    # ========================================================

    def load_posts(self):
        self.set_status("Loading posts from Firebase...")

        try:
            posts = []

            # Load both published posts and drafts.
            for document in db.collection(COLLECTION_NAME).stream():
                data = document.to_dict() or {}

                posts.append({
                    "id": document.id,
                    "title": str(data.get("title", "")),
                    "date": str(data.get("date", "")),
                    "body": str(data.get("body", "")),
                    "status": str(data.get("status", "draft"))
                })

            posts.sort(
                key=lambda post: post.get("date", ""),
                reverse=True
            )

            self.posts = posts
            self.display_posts()

            self.set_status(
                f"Loaded {len(posts)} posts from Firebase."
            )

        except Exception as error:
            self.set_status("Firebase error")

            messagebox.showerror(
                "Firebase Error",
                f"Could not load posts.\n\n{error}"
            )

    def display_posts(self):
        for widget in self.posts_frame.winfo_children():
            widget.destroy()

        count = len(self.posts)
        self.count_label.configure(
            text=f"{count} post" + ("" if count == 1 else "s")
        )

        if not self.posts:
            ctk.CTkLabel(
                self.posts_frame,
                text="No posts found.",
                text_color="gray"
            ).pack(pady=30)
            return

        for post in self.posts:
            self.create_post_button(post)

    def create_post_button(self, post):
        frame = ctk.CTkFrame(
            self.posts_frame,
            corner_radius=8
        )
        frame.pack(
            fill="x",
            padx=3,
            pady=4
        )

        title = post.get("title", "Untitled")
        if len(title) > 42:
            title = title[:42] + "..."

        ctk.CTkButton(
            frame,
            text=title or "Untitled",
            anchor="w",
            fg_color="transparent",
            hover_color=("#d9d9d9", "#333333"),
            command=lambda item=post: self.select_post(item)
        ).pack(
            fill="x",
            padx=5,
            pady=(5, 0)
        )

        post_status = post.get("status", "draft").lower()

        ctk.CTkLabel(
            frame,
            text=(
                f"{post.get('date', 'No date')}  |  "
                f"{post_status.upper()}"
            ),
            anchor="w",
            text_color=(
                "#65c98b" if post_status == "published"
                else "#e3b567"
            ),
            font=ctk.CTkFont(size=12)
        ).pack(
            fill="x",
            padx=12,
            pady=(0, 5)
        )

    def select_post(self, post):
        self.selected_post_id = post["id"]

        self.title_entry.delete(0, "end")
        self.title_entry.insert(0, post.get("title", ""))

        self.date_entry.delete(0, "end")
        self.date_entry.insert(0, post.get("date", ""))

        self.body_text.delete("1.0", "end")
        self.body_text.insert("1.0", post.get("body", ""))

        post_status = post.get("status", "draft").lower()
        if post_status not in ("published", "draft"):
            post_status = "draft"

        self.status_menu.set(post_status)

        self.set_status(
            f"Selected: {post.get('title', 'Untitled')}"
        )

    # ========================================================
    # VALIDATE POST FORM
    # ========================================================

    def get_form_data(self):
        title = self.title_entry.get().strip()
        post_date = self.date_entry.get().strip()
        body = self.body_text.get("1.0", "end").strip()
        post_status = self.status_menu.get().strip().lower()

        if not title:
            messagebox.showwarning(
                "Missing Title",
                "Enter a post title."
            )
            return None

        if not body:
            messagebox.showwarning(
                "Missing Body",
                "Enter the post body."
            )
            return None

        try:
            datetime.strptime(post_date, "%Y-%m-%d")
        except ValueError:
            messagebox.showwarning(
                "Invalid Date",
                "Use YYYY-MM-DD format, for example 2026-10-10."
            )
            return None

        if post_status not in ("published", "draft"):
            messagebox.showwarning(
                "Invalid Status",
                "Choose published or draft."
            )
            return None

        return {
            "title": title,
            "date": post_date,
            "body": body,
            "status": post_status
        }

    # ========================================================
    # ADD POST
    # ========================================================

    def add_post(self):
        data = self.get_form_data()
        if data is None:
            return

        try:
            db.collection(COLLECTION_NAME).add(data)

            saved_status = data["status"]

            self.clear_editor()
            self.load_posts()

            self.set_status(
                f"Post added successfully as {saved_status}."
            )

            messagebox.showinfo(
                "Post Added",
                f"Your post was saved as '{saved_status}'."
            )

        except Exception as error:
            messagebox.showerror(
                "Add Post Error",
                f"Could not add the post.\n\n{error}"
            )

    # ========================================================
    # UPDATE POST
    # ========================================================

    def update_post(self):
        if not self.selected_post_id:
            messagebox.showwarning(
                "No Post Selected",
                "Select a post before updating it."
            )
            return

        data = self.get_form_data()
        if data is None:
            return

        try:
            db.collection(COLLECTION_NAME).document(
                self.selected_post_id
            ).update(data)

            saved_status = data["status"]

            self.load_posts()
            self.set_status(
                f"Post updated successfully as {saved_status}."
            )

            messagebox.showinfo(
                "Post Updated",
                f"Your changes were saved.\n\n"
                f"Status: {saved_status}"
            )

        except Exception as error:
            messagebox.showerror(
                "Update Error",
                f"Could not update the post.\n\n{error}"
            )

    # ========================================================
    # DELETE POST
    # ========================================================

    def delete_post(self):
        if not self.selected_post_id:
            messagebox.showwarning(
                "No Post Selected",
                "Select a post before deleting it."
            )
            return

        title = self.title_entry.get().strip()

        confirmed = messagebox.askyesno(
            "Delete Post",
            f"Delete this post?\n\n{title}\n\n"
            "This action cannot be undone."
        )

        if not confirmed:
            return

        try:
            db.collection(COLLECTION_NAME).document(
                self.selected_post_id
            ).delete()

            self.clear_editor()
            self.load_posts()
            self.set_status("Post deleted successfully.")

            messagebox.showinfo(
                "Post Deleted",
                "The post was deleted from Firebase."
            )

        except Exception as error:
            messagebox.showerror(
                "Delete Error",
                f"Could not delete the post.\n\n{error}"
            )

    # ========================================================
    # CLEAR EDITOR
    # ========================================================

    def clear_editor(self):
        self.selected_post_id = None

        self.title_entry.delete(0, "end")

        self.date_entry.delete(0, "end")
        self.date_entry.insert(0, date.today().isoformat())

        self.body_text.delete("1.0", "end")

        # New posts default to published.
        self.status_menu.set("published")

        self.set_status("Ready for a new post.")

    def set_status(self, text):
        if hasattr(self, "status_label"):
            self.status_label.configure(text=text)

    # ========================================================
    # EMAIL SUBSCRIBERS TAB
    # ========================================================

    def build_email_tab(self, parent):
        parent.grid_columnconfigure(0, weight=1)
        parent.grid_rowconfigure(1, weight=1)

        ctk.CTkLabel(
            parent,
            text="Email Subscribers",
            font=ctk.CTkFont(size=24, weight="bold")
        ).grid(
            row=0,
            column=0,
            sticky="w",
            padx=15,
            pady=(15, 4)
        )

        ctk.CTkLabel(
            parent,
            text="Select subscribers and send personalized messages.",
            text_color="gray"
        ).grid(
            row=0,
            column=0,
            sticky="w",
            padx=15,
            pady=(48, 10)
        )

        content = ctk.CTkFrame(parent)
        content.grid(
            row=1,
            column=0,
            sticky="nsew",
            padx=10,
            pady=10
        )

        content.grid_columnconfigure(0, weight=1)
        content.grid_columnconfigure(1, weight=2)
        content.grid_rowconfigure(1, weight=1)

        # SUBSCRIBER CONTROLS

        controls = ctk.CTkFrame(
            content,
            fg_color="transparent"
        )
        controls.grid(
            row=0,
            column=0,
            sticky="ew",
            padx=10,
            pady=10
        )
        controls.grid_columnconfigure(0, weight=1)

        self.subscriber_count_label = ctk.CTkLabel(
            controls,
            text="Subscribers: 0",
            font=ctk.CTkFont(size=16, weight="bold")
        )
        self.subscriber_count_label.grid(
            row=0,
            column=0,
            sticky="w"
        )

        ctk.CTkButton(
            controls,
            text="Reload",
            width=90,
            command=self.load_subscribers
        ).grid(
            row=0,
            column=1,
            padx=(5, 0)
        )

        self.select_all_var = tk.BooleanVar(value=False)

        ctk.CTkCheckBox(
            controls,
            text="Select all",
            variable=self.select_all_var,
            command=self.toggle_all_subscribers
        ).grid(
            row=1,
            column=0,
            sticky="w",
            pady=10
        )

        self.subscriber_list = ctk.CTkScrollableFrame(content)
        self.subscriber_list.grid(
            row=1,
            column=0,
            sticky="nsew",
            padx=10,
            pady=(0, 10)
        )

        # EMAIL COMPOSER

        composer = ctk.CTkFrame(content)
        composer.grid(
            row=0,
            column=1,
            rowspan=2,
            sticky="nsew",
            padx=(5, 10),
            pady=10
        )

        composer.grid_columnconfigure(0, weight=1)
        composer.grid_rowconfigure(4, weight=1)

        ctk.CTkLabel(
            composer,
            text="Compose Email",
            font=ctk.CTkFont(size=20, weight="bold")
        ).grid(
            row=0,
            column=0,
            sticky="w",
            padx=15,
            pady=(15, 10)
        )

        ctk.CTkLabel(
            composer,
            text="Subject"
        ).grid(
            row=1,
            column=0,
            sticky="w",
            padx=15
        )

        self.email_subject_entry = ctk.CTkEntry(
            composer,
            placeholder_text="Enter email subject...",
            height=40
        )
        self.email_subject_entry.grid(
            row=2,
            column=0,
            sticky="ew",
            padx=15,
            pady=(5, 12)
        )

        ctk.CTkLabel(
            composer,
            text="Message — greeting is added automatically"
        ).grid(
            row=3,
            column=0,
            sticky="w",
            padx=15
        )

        self.email_body_text = ctk.CTkTextbox(
            composer,
            wrap="word"
        )
        self.email_body_text.grid(
            row=4,
            column=0,
            sticky="nsew",
            padx=15,
            pady=(5, 12)
        )

        ctk.CTkButton(
            composer,
            text="Send to Selected Subscribers",
            height=44,
            command=self.send_selected_emails
        ).grid(
            row=5,
            column=0,
            sticky="ew",
            padx=15,
            pady=(0, 15)
        )

        self.email_status_label = ctk.CTkLabel(
            parent,
            text="Load subscribers to begin.",
            anchor="w",
            text_color="gray"
        )
        self.email_status_label.grid(
            row=2,
            column=0,
            sticky="ew",
            padx=15,
            pady=(0, 8)
        )

        self.load_subscribers()

    # ========================================================
    # LOAD SUBSCRIBERS
    # ========================================================

    def load_subscribers(self):
        self.email_status_label.configure(
            text="Loading subscribers from Firebase..."
        )

        try:
            subscribers = []

            for document in db.collection(
                SUBSCRIBERS_COLLECTION
            ).stream():
                data = document.to_dict() or {}

                name = str(data.get("name", "")).strip()
                email = str(data.get("email", "")).strip()

                if not email or "@" not in email:
                    continue

                subscribers.append({
                    "id": document.id,
                    "name": name or "Subscriber",
                    "email": email
                })

            self.subscribers = subscribers
            self.display_subscribers()

            self.email_status_label.configure(
                text=f"Loaded {len(subscribers)} subscribers."
            )

        except Exception as error:
            self.email_status_label.configure(
                text="Could not load subscribers."
            )

            messagebox.showerror(
                "Subscriber Loading Error",
                f"Could not read the Firestore collection "
                f"'{SUBSCRIBERS_COLLECTION}'.\n\n{error}"
            )

    def display_subscribers(self):
        for widget in self.subscriber_list.winfo_children():
            widget.destroy()

        self.subscriber_checkboxes = {}
        self.select_all_var.set(False)

        self.subscriber_count_label.configure(
            text=f"Subscribers: {len(self.subscribers)}"
        )

        if not self.subscribers:
            ctk.CTkLabel(
                self.subscriber_list,
                text="No subscribers found.",
                text_color="gray"
            ).pack(pady=20)
            return

        for subscriber in self.subscribers:
            var = tk.BooleanVar(value=False)

            ctk.CTkCheckBox(
                self.subscriber_list,
                text=(
                    f"{subscriber['name']} — "
                    f"{subscriber['email']}"
                ),
                variable=var
            ).pack(
                fill="x",
                padx=5,
                pady=7
            )

            self.subscriber_checkboxes[subscriber["id"]] = (
                var,
                subscriber
            )

    def toggle_all_subscribers(self):
        selected = self.select_all_var.get()

        for var, subscriber in self.subscriber_checkboxes.values():
            var.set(selected)

    # ========================================================
    # SEND PERSONALIZED EMAILS
    # ========================================================

    def send_selected_emails(self):
        subject = self.email_subject_entry.get().strip()
        body = self.email_body_text.get("1.0", "end").strip()

        selected = [
            subscriber
            for var, subscriber in self.subscriber_checkboxes.values()
            if var.get()
        ]

        if not selected:
            messagebox.showwarning(
                "No Subscribers Selected",
                "Select at least one subscriber."
            )
            return

        if not subject:
            messagebox.showwarning(
                "Missing Subject",
                "Enter an email subject."
            )
            return

        if not body:
            messagebox.showwarning(
                "Missing Message",
                "Enter the email message."
            )
            return

        if not SMTP_EMAIL or not SMTP_PASSWORD:
            messagebox.showerror(
                "Email Configuration Missing",
                "SMTP_EMAIL or SMTP_PASSWORD is missing "
                "from your .env file."
            )
            return

        # Remove duplicate email addresses.
        unique_selected = []
        seen_emails = set()

        for subscriber in selected:
            address = subscriber["email"].lower()

            if address not in seen_emails:
                unique_selected.append(subscriber)
                seen_emails.add(address)

        if not messagebox.askyesno(
            "Confirm Email Sending",
            f"Send this email to {len(unique_selected)} "
            "unique subscriber(s)?\n\n"
            "Each person receives an individual email."
        ):
            return

        sent = 0
        failed = []

        self.email_status_label.configure(
            text="Connecting to the email server..."
        )
        self.update_idletasks()

        try:
            with smtplib.SMTP(
                SMTP_HOST,
                SMTP_PORT,
                timeout=30
            ) as server:
                server.ehlo()
                server.starttls()
                server.ehlo()

                server.login(SMTP_EMAIL, SMTP_PASSWORD)

                for subscriber in unique_selected:
                    try:
                        greeting = (
                            f"Dear {subscriber['name']},"
                        )
                        personalized_body = (
                            f"{greeting}\n\n{body}"
                        )

                        msg = EmailMessage()
                        msg["Subject"] = subject
                        msg["From"] = SMTP_EMAIL
                        msg["To"] = subscriber["email"]
                        msg.set_content(personalized_body)

                        server.send_message(msg)
                        sent += 1

                    except Exception as error:
                        failed.append(
                            f"{subscriber['email']}: {error}"
                        )

        except Exception as error:
            self.email_status_label.configure(
                text="Email connection failed."
            )

            messagebox.showerror(
                "Email Connection Error",
                "Could not connect or authenticate with the "
                f"email server.\n\n{error}"
            )
            return

        summary = (
            f"Successfully sent: {sent} | "
            f"Failed: {len(failed)}"
        )

        self.email_status_label.configure(text=summary)

        if failed:
            details = "\n".join(failed[:5])

            if len(failed) > 5:
                details += (
                    f"\n...and {len(failed) - 5} more."
                )

            messagebox.showwarning(
                "Email Sending Results",
                f"{summary}\n\nFailed recipients:\n{details}"
            )
        else:
            messagebox.showinfo(
                "Emails Sent",
                f"All {sent} email(s) were sent successfully."
            )


# ============================================================
# START APPLICATION
# ============================================================

if __name__ == "__main__":
    app = PostsManager()
    app.mainloop()
