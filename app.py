import tkinter as tk
from tkinter import filedialog, messagebox
import cv2
import numpy as np
from PIL import Image, ImageTk, ImageDraw
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak, Image as RLImage
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
import datetime
from io import BytesIO

class CrackAnalysisApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Crack Analysis Tool")
        self.geometry("1200x800")

        # --- Main Frames ---
        control_frame = tk.Frame(self, bd=2, relief=tk.RIDGE)
        control_frame.pack(side=tk.LEFT, fill=tk.Y, padx=10, pady=10)

        self.image_frame = tk.Frame(self, bd=2, relief=tk.RIDGE)
        self.image_frame.pack(side=tk.RIGHT, expand=True, fill=tk.BOTH, padx=10, pady=10)
        self.image_frame.bind("<Configure>", self.on_resize)

        # --- Controls ---
        # File Upload
        upload_button = tk.Button(control_frame, text="Upload Image", command=self.upload_image)
        upload_button.pack(pady=10, padx=10, fill=tk.X)

        # Wall Type
        tk.Label(control_frame, text="Wall Type:").pack(pady=5, padx=10, anchor=tk.W)
        self.wall_type_var = tk.StringVar(self)
        self.wall_type_var.set("Concrete") # default value
        wall_type_options = ["Concrete", "Brick", "Plaster"]
        wall_type_menu = tk.OptionMenu(control_frame, self.wall_type_var, *wall_type_options)
        wall_type_menu.pack(pady=5, padx=10, fill=tk.X)

        # Structure Age
        tk.Label(control_frame, text="Structure Age (years):").pack(pady=5, padx=10, anchor=tk.W)
        self.age_entry = tk.Entry(control_frame)
        self.age_entry.pack(pady=5, padx=10, fill=tk.X)
        self.age_entry.insert(0, "50")

        # Location
        tk.Label(control_frame, text="Location:").pack(pady=5, padx=10, anchor=tk.W)
        self.location_entry = tk.Entry(control_frame)
        self.location_entry.pack(pady=5, padx=10, fill=tk.X)

        # Latitude
        tk.Label(control_frame, text="Latitude:").pack(pady=5, padx=10, anchor=tk.W)
        self.latitude_entry = tk.Entry(control_frame)
        self.latitude_entry.pack(pady=5, padx=10, fill=tk.X)

        # Longitude
        tk.Label(control_frame, text="Longitude:").pack(pady=5, padx=10, anchor=tk.W)
        self.longitude_entry = tk.Entry(control_frame)
        self.longitude_entry.pack(pady=5, padx=10, fill=tk.X)

        # Area Selection
        self.select_area_button = tk.Button(control_frame, text="Select Area", command=self.start_selection)
        self.select_area_button.pack(pady=10, padx=10, fill=tk.X)
        self.select_area_button.config(state=tk.DISABLED)

        # Analysis
        analyze_button = tk.Button(control_frame, text="Analyze Cracks", command=self.analyze_cracks)
        analyze_button.pack(pady=20, padx=10, fill=tk.X)

        # Report
        self.report_button = tk.Button(control_frame, text="Generate Report", command=self.generate_report)
        self.report_button.pack(pady=10, padx=10, fill=tk.X)
        self.report_button.config(state=tk.DISABLED)

        # Download Image
        self.download_image_button = tk.Button(control_frame, text="Download Annotated Image", command=self.download_annotated_image)
        self.download_image_button.pack(pady=10, padx=10, fill=tk.X)
        self.download_image_button.config(state=tk.DISABLED)

        # --- Image Display ---
        self.canvas = tk.Canvas(self.image_frame, bg="gray")
        self.canvas.pack(expand=True, fill=tk.BOTH)

        # --- App State ---
        self.image_path = None
        self.original_image = None
        self.tk_image = None
        self.annotated_image = None
        self.active_image = None
        self.selection_rect = None
        self.selection_start_canvas = None
        self.selection_end_canvas = None
        self.image_scale_factor = 1.0
        self.display_offset = (0, 0)
        self.crack_data = []

    def upload_image(self):
        self.image_path = filedialog.askopenfilename(filetypes=[("Image Files", "*.jpg *.jpeg *.png")])
        if self.image_path:
            self.original_image = Image.open(self.image_path)
            self.active_image = self.original_image
            self.display_image(self.active_image)
            self.select_area_button.config(state=tk.NORMAL)

    def display_image(self, img):
        self.canvas.delete("all")
        self.update_idletasks()

        canvas_width = self.canvas.winfo_width()
        canvas_height = self.canvas.winfo_height()

        if canvas_width <= 1 or canvas_height <= 1:
            return

        # Define a padding factor to prevent the image from filling the entire frame
        padding_factor = 0.9
        target_width = canvas_width * padding_factor
        target_height = canvas_height * padding_factor

        img_width, img_height = img.size
        # Calculate the ratio to fit within the padded target area, but don't upscale small images beyond their original size
        ratio = min(target_width / img_width, target_height / img_height)
        if ratio > 1.0: # Don't upscale beyond original size
            ratio = 1.0
        self.image_scale_factor = ratio
        
        new_width = int(img_width * ratio)
        new_height = int(img_height * ratio)
        
        resized_img = img.resize((new_width, new_height), Image.Resampling.LANCZOS)
        self.tk_image = ImageTk.PhotoImage(resized_img)

        x_offset = (canvas_width - new_width) // 2
        y_offset = (canvas_height - new_height) // 2
        self.display_offset = (x_offset, y_offset)

        self.canvas.create_image(x_offset, y_offset, anchor=tk.NW, image=self.tk_image)
        self.canvas.config(scrollregion=self.canvas.bbox(tk.ALL))

    def on_resize(self, event):
        if self.active_image:
            self.display_image(self.active_image)

    def start_selection(self):
        self.canvas.bind("<ButtonPress-1>", self.on_button_press)
        self.canvas.bind("<B1-Motion>", self.on_mouse_drag)
        self.canvas.bind("<ButtonRelease-1>", self.on_button_release)

    def on_button_press(self, event):
        self.selection_start_canvas = (event.x, event.y)
        self.selection_rect = self.canvas.create_rectangle(event.x, event.y, event.x, event.y, outline="red", width=2)

    def on_mouse_drag(self, event):
        if self.selection_rect:
            self.canvas.coords(self.selection_rect, self.selection_start_canvas[0], self.selection_start_canvas[1], event.x, event.y)

    def on_button_release(self, event):
        self.selection_end_canvas = (event.x, event.y)
        self.canvas.unbind("<ButtonPress-1>")
        self.canvas.unbind("<B1-Motion>")
        self.canvas.unbind("<ButtonRelease-1>")

    def analyze_cracks(self):
        if not self.original_image:
            messagebox.showerror("Error", "Please upload an image first.")
            return

        img_cv = cv2.cvtColor(np.array(self.original_image), cv2.COLOR_RGB2BGR)

        if self.selection_start_canvas and self.selection_end_canvas:
            # Convert canvas selection coordinates to original image coordinates
            cx1, cy1 = self.selection_start_canvas
            cx2, cy2 = self.selection_end_canvas
            
            offset_x, offset_y = self.display_offset
            scale = self.image_scale_factor

            # Clamp coordinates to be within the displayed image area
            img_disp_w = self.original_image.width * scale
            img_disp_h = self.original_image.height * scale
            cx1 = max(offset_x, min(cx1, offset_x + img_disp_w))
            cy1 = max(offset_y, min(cy1, offset_y + img_disp_h))
            cx2 = max(offset_x, min(cx2, offset_x + img_disp_w))
            cy2 = max(offset_y, min(cy2, offset_y + img_disp_h))

            # Convert to original image coordinates
            orig_x1 = int((cx1 - offset_x) / scale)
            orig_y1 = int((cy1 - offset_y) / scale)
            orig_x2 = int((cx2 - offset_x) / scale)
            orig_y2 = int((cy2 - offset_y) / scale)

            # Crop the original cv image, ensuring coordinates are ordered correctly
            start_x = min(orig_x1, orig_x2)
            end_x = max(orig_x1, orig_x2)
            start_y = min(orig_y1, orig_y2)
            end_y = max(orig_y1, orig_y2)
            
            # Ensure crop area is not empty
            if start_x < end_x and start_y < end_y:
                img_cv = img_cv[start_y:end_y, start_x:end_x]

        gray = cv2.cvtColor(img_cv, cv2.COLOR_BGR2GRAY)
        blurred = cv2.GaussianBlur(gray, (5, 5), 0)
        edges = cv2.Canny(blurred, 50, 150)
        contours, _ = cv2.findContours(edges, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

        annotated_cv = img_cv.copy()
        self.crack_data = []
        crack_count = 0
        for contour in contours:
            area = cv2.contourArea(contour)
            perimeter = cv2.arcLength(contour, True)
            if area > 50: # Filter out small noise
                x, y, w, h = cv2.boundingRect(contour)
                
                # Shape analysis
                aspect_ratio = float(w) / h if h > 0 else 0
                is_line = aspect_ratio > 3 or aspect_ratio < 0.33

                if is_line:
                    severity = "Hairline"
                    color = (0, 255, 0)  # Green
                else: # It's a hole or a more complex shape
                    if area < 1000:
                        severity = "Moderate"
                        color = (0, 165, 255)  # Orange
                    else:
                        severity = "Severe"
                        color = (0, 0, 255)  # Red

                cv2.drawContours(annotated_cv, [contour], -1, color, 2)
                cv2.putText(annotated_cv, severity, (x, y - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2)
                crack_count += 1
                self.crack_data.append((
                    f"Crack {crack_count}",
                    f"{area:.2f}",
                    f"{perimeter:.2f}",
                    severity,
                    f"{x}, {y}",
                    f"{w}x{h}"
                ))

        cv2.putText(annotated_cv, f"Detected Cracks: {crack_count}", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 255), 2)
        cv2.putText(annotated_cv, f"Wall Type: {self.wall_type_var.get()}", (10, 60), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)

        self.annotated_image = Image.fromarray(cv2.cvtColor(annotated_cv, cv2.COLOR_BGR2RGB))
        self.active_image = self.annotated_image
        self.display_image(self.active_image)
        self.report_button.config(state=tk.NORMAL)
        self.download_image_button.config(state=tk.NORMAL)

    def generate_report(self):
        if not self.annotated_image:
            messagebox.showerror("Error", "Please analyze the image first.")
            return

        save_path = filedialog.asksaveasfilename(defaultextension=".pdf", filetypes=[("PDF Files", "*.pdf")])
        if not save_path:
            return

        doc = SimpleDocTemplate(save_path, pagesize=A4, topMargin=20*mm, bottomMargin=20*mm, leftMargin=20*mm, rightMargin=20*mm)
        styles = getSampleStyleSheet()
        story = []

        # --- Cover Page ---
        story.append(Paragraph("Structural Crack Analysis Report", ParagraphStyle(name='Title', fontSize=24, alignment=TA_CENTER, spaceAfter=20)))
        story.append(Spacer(1, 50*mm))
        story.append(Paragraph(f"<b>Date of Report:</b> {datetime.datetime.now().strftime('%Y-%m-%d')}", styles['Normal']))
        story.append(Paragraph(f"<b>Location:</b> {self.location_entry.get()}", styles['Normal']))
        story.append(Paragraph(f"<b>Structure Type:</b> {self.wall_type_var.get()}", styles['Normal']))
        story.append(PageBreak())

        # --- Report Header ---
        story.append(Paragraph("Crack Analysis Details", styles['h1']))
        story.append(Spacer(1, 10*mm))

        # --- Metadata ---
        meta_data = [
            [Paragraph("<b>Date of Analysis:</b>", styles['Normal']), Paragraph(datetime.datetime.now().strftime('%Y-%m-%d %H:%M'), styles['Normal'])],
            [Paragraph("<b>Wall Type:</b>", styles['Normal']), Paragraph(self.wall_type_var.get(), styles['Normal'])],
            [Paragraph("<b>Structure Age:</b>", styles['Normal']), Paragraph(f"{self.age_entry.get()} years", styles['Normal'])],
            [Paragraph("<b>Location:</b>", styles['Normal']), Paragraph(self.location_entry.get(), styles['Normal'])],
            [Paragraph("<b>Coordinates:</b>", styles['Normal']), Paragraph(f"{self.latitude_entry.get()}, {self.longitude_entry.get()}", styles['Normal'])]
        ]
        meta_table = Table(meta_data, colWidths=[50*mm, 120*mm])
        meta_table.setStyle(TableStyle([
            ('VALIGN', (0,0), (-1,-1), 'TOP'),
            ('LINEBELOW', (0,0), (-1,-1), 1, colors.lightgrey)
        ]))
        story.append(meta_table)
        story.append(Spacer(1, 10*mm))

        # --- Crack Summary Table ---
        story.append(Paragraph("CRACK SUMMARY", styles['h2']))
        severities = [c[3] for c in self.crack_data]
        summary_data = [
            ["Severity", "Count", "Recommendation"],
            ["Hairline", severities.count('Hairline'), "Monitor"],
            ["Moderate", severities.count('Moderate'), "Repair"],
            ["Severe", severities.count('Severe'), "Immediate Action"]
        ]
        summary_table = Table(summary_data, colWidths=[40*mm, 30*mm, 100*mm])
        summary_table.setStyle(TableStyle([
            ('BACKGROUND', (0,0), (-1,0), colors.darkblue),
            ('TEXTCOLOR', (0,0), (-1,0), colors.whitesmoke),
            ('ALIGN', (0,0), (-1,-1), 'CENTER'),
            ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
            ('GRID', (0,0), (-1,-1), 1, colors.black)
        ]))
        story.append(summary_table)
        story.append(Spacer(1, 10*mm))

        # --- Annotated Image ---
        story.append(Paragraph("ANNOTATED IMAGE", styles['h2']))
        img_buffer = BytesIO()
        self.annotated_image.save(img_buffer, format="PNG")
        img_buffer.seek(0)
        rl_image = RLImage(img_buffer, width=180*mm, height=120*mm, kind='proportional')
        story.append(rl_image)
        story.append(PageBreak())

        # --- Crack Inventory ---
        story.append(Paragraph("CRACK INVENTORY", styles['h2']))
        if self.crack_data:
            table_data = [["ID", "Severity", "Position (X,Y)", "Dimensions (WxH)", "Area (px^2)"]]
            for crack in self.crack_data:
                table_data.append([crack[0], crack[3], crack[4], crack[5], crack[1]])
            
            inventory_table = Table(table_data, colWidths=[20*mm, 30*mm, 40*mm, 40*mm, 40*mm])
            inventory_table.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.darkblue),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
                ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('GRID', (0, 0), (-1, -1), 1, colors.black)
            ]))
            story.append(inventory_table)
        else:
            story.append(Paragraph("No cracks were detected.", styles['Normal']))

        # --- Structural Analysis Summary ---
        story.append(Paragraph("STRUCTURAL ANALYSIS SUMMARY", styles['h2']))
        total_cracks = len(self.crack_data)
        severities = [c[3] for c in self.crack_data]
        severe_cracks = severities.count('Severe')
        moderate_cracks = severities.count('Moderate')

        summary_text = f"The analysis identified a total of {total_cracks} cracks. "
        if severe_cracks > 0:
            summary_text += f"The presence of {severe_cracks} severe cracks suggests significant structural concerns that require immediate attention. "
        if moderate_cracks > 0:
            summary_text += f"Additionally, {moderate_cracks} moderate cracks were found, which may indicate developing issues. "
        if total_cracks == 0:
            summary_text = "No significant cracks were detected, indicating the structure is in good condition."
        
        story.append(Paragraph(summary_text, styles['Normal']))
        story.append(Spacer(1, 10*mm))

        # --- Conclusion & Recommendations ---
        story.append(Paragraph("CONCLUSION & RECOMMENDATIONS", styles['h2']))
        if severe_cracks > 0:
            conclusion_text = "<b>Conclusion:</b> The structure is at high risk. Immediate intervention is required to address severe cracking and prevent catastrophic failure."
            recommendations = "1. Appoint a structural engineer for an emergency on-site assessment.\n2. Restrict access to the affected areas immediately.\n3. Prepare for significant structural repairs or reinforcement."
        elif moderate_cracks > 0:
            conclusion_text = "<b>Conclusion:</b> The structure shows signs of moderate distress. While not in immediate danger, the cracks are likely to worsen if left unaddressed."
            recommendations = "1. Schedule a professional inspection to determine the root cause of the cracks.\n2. Implement a monitoring program to track crack growth over the next 3-6 months.\n3. Plan for corrective repairs to mitigate further damage."
        else:
            conclusion_text = "<b>Conclusion:</b> The structure appears to be in a stable condition. The detected hairline cracks are likely non-structural and pose no immediate risk."
            recommendations = "1. No immediate structural intervention is required.\n2. Seal hairline cracks to prevent moisture ingress, which can accelerate degradation.\n3. Conduct a routine follow-up inspection in 12-18 months."
        
        story.append(Paragraph(conclusion_text, styles['Normal']))
        story.append(Spacer(1, 5*mm))
        story.append(Paragraph("<b>Recommendations:</b>", styles['Normal']))
        story.append(Paragraph(recommendations, styles['Normal']))

        doc.build(story)
        messagebox.showinfo("Success", f"Report saved to {save_path}")

    def download_annotated_image(self):
        if not self.annotated_image:
            messagebox.showerror("Error", "Please analyze the image first.")
            return

        save_path = filedialog.asksaveasfilename(defaultextension=".png", filetypes=[("PNG Files", "*.png")])
        if save_path:
            self.annotated_image.save(save_path)
            messagebox.showinfo("Success", f"Image saved to {save_path}")

if __name__ == "__main__":
    app = CrackAnalysisApp()
    app.mainloop()