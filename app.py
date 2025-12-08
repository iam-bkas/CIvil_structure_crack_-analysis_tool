import tkinter as tk
from tkinter import filedialog, messagebox, ttk
import cv2
import numpy as np
from PIL import Image, ImageTk
from reportlab.lib.pagesizes import letter
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Image as ReportLabImage, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib import colors
from reportlab.lib.units import inch, mm
import datetime
import os
import traceback

class CrackAnalysisTool(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Structural Crack Analysis Tool")
        self.geometry("1200x800")

        # --- State Variables ---
        self.image_path = None
        self.active_image = None
        self.original_image = None
        self.processed_image = None
        self.crack_data = []
        self.image_scale_factor = 1.0
        self.is_manual_editing = False
        self.selected_crack_index = None
        self.eraser_active = False
        self.is_drawing_mode = False
        self.current_drawing = []
        self.pan_start_x = 0
        self.pan_start_y = 0
        self.current_severity = "Moderate" # Default severity for new cracks
        self.eraser_radius = 10
        self.display_info = {}
        self.is_selecting_area = False
        self.selection_rect = None
        self.selection_start_x = 0
        self.selection_start_y = 0

        # --- Calibration Variables ---
        self.pixels_per_mm = tk.DoubleVar(value=10.0)
        self.ref_length_px = tk.DoubleVar(value=100.0)
        self.ref_length_mm = tk.DoubleVar(value=10.0)
        self.use_reference_cal = tk.BooleanVar(value=False)

        # --- Severity Threshold Variables ---
        #-----Currently, the thresholds for classifying a crack as "Hairline," "Moderate," or "Severe" are hardcoded in the analyze_cracks function. 
        #----For example, any crack with an area greater than 50 pixels but less than 75 is considered "Hairline."
        self.moderate_threshold = tk.IntVar(value=75)
        self.severe_threshold = tk.IntVar(value=750)

        # --- UI Frames ---
        control_frame = tk.Frame(self, bd=2, relief=tk.RIDGE)
        control_frame.pack(side=tk.LEFT, fill=tk.Y, padx=10, pady=10)

        self.image_frame = tk.Frame(self, bd=2, relief=tk.SUNKEN)
        self.image_frame.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True, padx=10, pady=10)
        self.image_frame.bind("<Configure>", self.on_resize)

        # --- Control Frame Widgets ---
        # Project Info
        project_info_frame = tk.LabelFrame(control_frame, text="Project Information")
        project_info_frame.pack(pady=10, padx=10, fill=tk.X)

        tk.Label(project_info_frame, text="Wall Type:").grid(row=0, column=0, sticky=tk.W, padx=5, pady=2)
        self.wall_type_entry = tk.Entry(project_info_frame)
        self.wall_type_entry.grid(row=0, column=1, padx=5, pady=2)

        tk.Label(project_info_frame, text="Structure Age (years):").grid(row=1, column=0, sticky=tk.W, padx=5, pady=2)
        self.structure_age_entry = tk.Entry(project_info_frame)
        self.structure_age_entry.grid(row=1, column=1, padx=5, pady=2)

        tk.Label(project_info_frame, text="Location:").grid(row=2, column=0, sticky=tk.W, padx=5, pady=2)
        self.location_entry = tk.Entry(project_info_frame)
        self.location_entry.grid(row=2, column=1, padx=5, pady=2)


        # --- Calibration Settings ---
        calibration_frame = tk.LabelFrame(control_frame, text="Calibration Settings")
        calibration_frame.pack(pady=10, padx=10, fill=tk.X)

        tk.Label(calibration_frame, text="Pixels per Millimeter:").grid(row=0, column=0, sticky=tk.W, padx=5, pady=2)
        self.pixels_per_mm_entry = tk.Entry(calibration_frame, textvariable=self.pixels_per_mm)
        self.pixels_per_mm_entry.grid(row=0, column=1, padx=5, pady=2)

        tk.Label(calibration_frame, text="Reference Length (px):").grid(row=1, column=0, sticky=tk.W, padx=5, pady=2)
        self.ref_length_px_entry = tk.Entry(calibration_frame, textvariable=self.ref_length_px)
        self.ref_length_px_entry.grid(row=1, column=1, padx=5, pady=2)

        tk.Label(calibration_frame, text="Reference Length (mm):").grid(row=2, column=0, sticky=tk.W, padx=5, pady=2)
        self.ref_length_mm_entry = tk.Entry(calibration_frame, textvariable=self.ref_length_mm)
        self.ref_length_mm_entry.grid(row=2, column=1, padx=5, pady=2)

        self.use_reference_checkbox = tk.Checkbutton(calibration_frame, text="Use Reference Calibration", variable=self.use_reference_cal, command=self.toggle_calibration_mode)
        self.use_reference_checkbox.grid(row=3, columnspan=2, pady=5)

        # --- Severity Thresholds ---
        threshold_frame = tk.LabelFrame(control_frame, text="Severity Thresholds (pixel area)")
        threshold_frame.pack(pady=10, padx=10, fill=tk.X)

        tk.Label(threshold_frame, text="Moderate >=").grid(row=0, column=0, sticky=tk.W, padx=5, pady=2)
        self.moderate_threshold_entry = tk.Entry(threshold_frame, textvariable=self.moderate_threshold, width=10)
        self.moderate_threshold_entry.grid(row=0, column=1, padx=5, pady=2)

        tk.Label(threshold_frame, text="Severe >=").grid(row=1, column=0, sticky=tk.W, padx=5, pady=2)
        self.severe_threshold_entry = tk.Entry(threshold_frame, textvariable=self.severe_threshold, width=10)
        self.severe_threshold_entry.grid(row=1, column=1, padx=5, pady=2)




        # Main Buttons
        tk.Button(control_frame, text="Upload Image", command=self.upload_image).pack(pady=5, padx=10, fill=tk.X)
        tk.Button(control_frame, text="Analyze Cracks", command=self.analyze_cracks).pack(pady=5, padx=10, fill=tk.X)
        tk.Button(control_frame, text="Generate Report", command=self.generate_report).pack(pady=5, padx=10, fill=tk.X)

        tk.Button(control_frame, text="Download Image", command=self.download_image).pack(pady=5, padx=10, fill=tk.X)

        # Zoom and Edit Buttons
        zoom_edit_frame = tk.Frame(control_frame)
        zoom_edit_frame.pack(pady=10, padx=10)
        tk.Button(zoom_edit_frame, text="Zoom In", command=self.zoom_in).pack(side=tk.LEFT, padx=5)
        tk.Button(zoom_edit_frame, text="Zoom Out", command=self.zoom_out).pack(side=tk.LEFT, padx=5)
        tk.Button(zoom_edit_frame, text="Manual Edit", command=self.toggle_manual_edit).pack(side=tk.LEFT, padx=5)
        tk.Button(zoom_edit_frame, text="Select Area", command=self.activate_selection_mode).pack(side=tk.LEFT, padx=5)
        tk.Button(zoom_edit_frame, text="Clear Selection", command=self.clear_selection).pack(side=tk.LEFT, padx=5)

        # Manual Edit Frame (Initially hidden)
        self.manual_edit_frame = tk.LabelFrame(control_frame, text="Manual Editing")
        self.manual_edit_frame.pack_forget()

        tk.Label(self.manual_edit_frame, text="Set Severity:").pack(pady=5)

        severity_button_frame = tk.Frame(self.manual_edit_frame)
        severity_button_frame.pack(pady=5, padx=10)

        tk.Button(severity_button_frame, text="Hairline", bg="green", fg="white", command=lambda: self.set_crack_severity("Hairline")).pack(side=tk.LEFT, padx=5)
        tk.Button(severity_button_frame, text="Moderate", bg="orange", fg="white", command=lambda: self.set_crack_severity("Moderate")).pack(side=tk.LEFT, padx=5)
        tk.Button(severity_button_frame, text="Severe", bg="red", fg="white", command=lambda: self.set_crack_severity("Severe")).pack(side=tk.LEFT, padx=5)

        tk.Button(self.manual_edit_frame, text="Add Crack", command=self.activate_drawing_mode).pack(pady=5, padx=10, fill=tk.X)
        tk.Button(self.manual_edit_frame, text="Eraser", command=self.activate_eraser).pack(pady=5, padx=10, fill=tk.X)

        # --- Image Canvas ---
        self.canvas = tk.Canvas(self.image_frame, bg='gray')
        self.canvas.pack(fill=tk.BOTH, expand=True)
        self.canvas.bind("<ButtonPress-2>", self.start_pan)
        self.canvas.bind("<B2-Motion>", self.pan_image)
        self.canvas.bind("<ButtonRelease-2>", self.end_pan)

        # Bind left mouse button for panning (will be managed in toggle_manual_edit)
        self.canvas.bind("<ButtonPress-1>", self.start_pan)
        self.canvas.bind("<B1-Motion>", self.pan_image)
        self.canvas.bind("<ButtonRelease-1>", self.end_pan)

    def toggle_calibration_mode(self):
        if self.use_reference_cal.get():
            self.pixels_per_mm_entry.config(state=tk.DISABLED)
        else:
            self.pixels_per_mm_entry.config(state=tk.NORMAL)


    def start_selection(self, event):
        self.selection_start_x = event.x
        self.selection_start_y = event.y
        if self.selection_rect:
            self.canvas.delete(self.selection_rect)
        self.selection_rect = self.canvas.create_rectangle(self.selection_start_x, self.selection_start_y, self.selection_start_x, self.selection_start_y, outline='red', width=2)

    def update_selection(self, event):
        self.canvas.coords(self.selection_rect, self.selection_start_x, self.selection_start_y, event.x, event.y)

    def end_selection(self, event):
        self.canvas.config(cursor="")
        # Store the final rectangle coordinates
        self.selection_rect_coords = (self.selection_start_x, self.selection_start_y, event.x, event.y)
        # Re-enable panning
        self.canvas.bind("<ButtonPress-1>", self.start_pan)
        self.canvas.bind("<B1-Motion>", self.pan_image)
        self.canvas.bind("<ButtonRelease-1>", self.end_pan)


    def activate_selection_mode(self):
        self.is_selecting_area = True
        self.is_manual_editing = False # Ensure other modes are off
        self.canvas.config(cursor="crosshair")
        # Temporarily unbind other mouse events to avoid conflicts
        self.canvas.unbind("<B1-Motion>")
        self.canvas.unbind("<ButtonRelease-1>")
        # Bind for selection
        self.canvas.bind("<ButtonPress-1>", self.start_selection)
        self.canvas.bind("<B1-Motion>", self.update_selection)
        self.canvas.bind("<ButtonRelease-1>", self.end_selection)

    def clear_selection(self):
        self.selection_rect = None
        self.is_selecting_area = False
        self.canvas.config(cursor="")
        self.display_image(self.active_image) # Redraw to remove rect
        # Re-enable panning
        self.canvas.bind("<ButtonPress-1>", self.start_pan)
        self.canvas.bind("<B1-Motion>", self.pan_image)
        self.canvas.bind("<ButtonRelease-1>", self.end_pan)


    def upload_image(self):
        self.image_path = filedialog.askopenfilename(filetypes=[("Image files", "*.jpg *.jpeg *.png *.bmp")])
        if not self.image_path:
            return

        self.original_image = cv2.imread(self.image_path)
        if self.original_image is None:
            messagebox.showerror("Error", "Failed to load image. Please select a valid image file.")
            return

        self.active_image = self.original_image.copy()
        self.image_scale_factor = 1.0
        self.crack_data = []
        self.display_image(self.active_image)

    def display_image(self, img, canvas_x=None, canvas_y=None):
        if img is None:
            return

        frame_w = self.image_frame.winfo_width()
        frame_h = self.image_frame.winfo_height()
        if frame_w <= 1 or frame_h <= 1:
            self.after(50, lambda: self.display_image(img)) # Reschedule if frame not ready
            return

        img_h, img_w, _ = img.shape

        # Calculate the base scale to fit the image with padding, but don't upscale small images
        base_scale = min((frame_w * 0.9) / img_w, (frame_h * 0.9) / img_h, 1.0)
        
        final_scale = base_scale * self.image_scale_factor

        # Prevent zooming out too far
        if final_scale * img_w < 50 or final_scale * img_h < 50:
            final_scale = max(50 / img_w, 50 / img_h)
            self.image_scale_factor = final_scale / base_scale

        final_w, final_h = int(img_w * final_scale), int(img_h * final_scale)

        if final_w <= 0 or final_h <= 0:
            return

        resized_img = cv2.resize(img, (final_w, final_h), interpolation=cv2.INTER_AREA)
        
        img_rgb = cv2.cvtColor(resized_img, cv2.COLOR_BGR2RGB)
        self.photo = ImageTk.PhotoImage(image=Image.fromarray(img_rgb))

        self.canvas.delete("all")
        if canvas_x is None:
            canvas_x = frame_w // 2
        if canvas_y is None:
            canvas_y = frame_h // 2
        self.canvas.create_image(canvas_x, canvas_y, anchor=tk.CENTER, image=self.photo)
        if self.selection_rect and hasattr(self, 'selection_rect_coords'):
            self.canvas.create_rectangle(self.selection_rect_coords, outline='red', width=2)
        self.canvas.config(scrollregion=self.canvas.bbox(tk.ALL))

        # Store display info for coordinate conversion
        self.display_info = {
            "canvas_x": canvas_x,
            "canvas_y": canvas_y,
            "final_w": final_w,
            "final_h": final_h,
            "original_w": img_w,
            "original_h": img_h,
            "final_scale": final_scale
        }

    def on_resize(self, event):
        self.display_image(self.active_image)

    def analyze_cracks(self):
        if self.original_image is None:
            messagebox.showerror("Error", "Please upload an image first.")
            return

        # --- Calibration Logic ---
        try:
            if self.use_reference_cal.get():
                ref_px = self.ref_length_px.get()
                ref_mm = self.ref_length_mm.get()
                if ref_px > 0 and ref_mm > 0:
                    self.pixels_per_mm.set(ref_px / ref_mm)
                else:
                    messagebox.showerror("Error", "Reference lengths must be greater than zero.")
                    return
            
            pixels_per_mm = self.pixels_per_mm.get()
            if pixels_per_mm <= 0:
                messagebox.showerror("Error", "Pixels per Millimeter must be a positive number.")
                return
        except (tk.TclError, ValueError):
            messagebox.showerror("Error", "Invalid calibration value. Please enter a valid number.")
            return

        # --- Get Severity Thresholds ---
        try:
            moderate_thresh = self.moderate_threshold.get()
            severe_thresh = self.severe_threshold.get()
            if moderate_thresh <= 0 or severe_thresh <= 0:
                messagebox.showerror("Error", "Threshold values must be positive.")
                return
            if severe_thresh <= moderate_thresh:
                messagebox.showerror("Error", "Severe threshold must be greater than Moderate threshold.")
                return
        except (tk.TclError, ValueError):
            messagebox.showerror("Error", "Invalid threshold value. Please enter a valid number.")
            return



        analysis_image = self.original_image
        if self.selection_rect and hasattr(self, 'selection_rect_coords'):
            x1, y1, x2, y2 = self.selection_rect_coords
            # Convert canvas coords to original image coords
            info = self.display_info
            start_x = info["canvas_x"] - info["final_w"] / 2
            start_y = info["canvas_y"] - info["final_h"] / 2

            orig_x1 = int((x1 - start_x) / info["final_scale"])
            orig_y1 = int((y1 - start_y) / info["final_scale"])
            orig_x2 = int((x2 - start_x) / info["final_scale"])
            orig_y2 = int((y2 - start_y) / info["final_scale"])

            # Ensure coordinates are within image bounds and correctly ordered
            orig_x1, orig_x2 = sorted((orig_x1, orig_x2))
            orig_y1, orig_y2 = sorted((orig_y1, orig_y2))
            orig_x1 = max(0, orig_x1)
            orig_y1 = max(0, orig_y1)
            orig_x2 = min(info["original_w"], orig_x2)
            orig_y2 = min(info["original_h"], orig_y2)

            analysis_image = self.original_image[orig_y1:orig_y2, orig_x1:orig_x2]

        gray = cv2.cvtColor(analysis_image, cv2.COLOR_BGR2GRAY)
        blurred = cv2.GaussianBlur(gray, (5, 5), 0)
        edges = cv2.Canny(blurred, 50, 150)

        contours, _ = cv2.findContours(edges, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

        self.processed_image = self.original_image.copy()
        self.crack_data = []
        hairline_count, moderate_count, severe_count = 0, 0, 0

        # Define offset if a selection exists
        offset_x, offset_y = 0, 0
        if self.selection_rect and hasattr(self, 'selection_rect_coords') and 'orig_x1' in locals():
            offset_x = orig_x1
            offset_y = orig_y1

        for contour in contours:
            area = cv2.contourArea(contour)
            if area > 50:  # Filter out small noise
                offset_contour = contour + [offset_x, offset_y]
                x, y, w, h = cv2.boundingRect(offset_contour)

                # Severity classification based on area first, then shape
                if area > severe_thresh:
                    severity = "Severe"
                    color = (0, 0, 255)  # Red
                    severe_count += 1
                    crack_id = f"Severe {severe_count}"
                elif area >= moderate_thresh:
                    severity = "Moderate"
                    color = (0, 165, 255)  # Orange
                    moderate_count += 1
                    crack_id = f"Moderate {moderate_count}"
                else:  # area < moderate_thresh
                    severity = "Hairline"
                    color = (0, 255, 0)  # Green
                    hairline_count += 1
                    crack_id = f"Hairline {hairline_count}"

                cv2.drawContours(self.processed_image, [offset_contour], -1, color, 2)

                # Convert pixel measurements to mm
                area_mm = area / (pixels_per_mm ** 2)
                perimeter_mm = cv2.arcLength(offset_contour, True) / pixels_per_mm
                w_mm = w / pixels_per_mm
                h_mm = h / pixels_per_mm

                self.crack_data.append({
                    "id": crack_id,
                    "area": f"{area_mm:.2f}",
                    "perimeter": f"{perimeter_mm:.2f}",
                    "severity": severity,
                    "position": f"{x}, {y}",
                    "dimensions": f"{w_mm:.2f}x{h_mm:.2f}",
                    "contour": offset_contour
                })

        self.active_image = self.processed_image
        self.display_image(self.active_image)
        messagebox.showinfo("Analysis Complete", f"Found {len(self.crack_data)} cracks.")

    def generate_report(self):
        try:
            if not self.crack_data:
                messagebox.showerror("Error", "Please analyze an image for cracks first.")
                return

            report_path = filedialog.asksaveasfilename(
                defaultextension=".pdf",
                filetypes=[("PDF files", "*.pdf"), ("All files", "*.*")]
            )
            if not report_path:
                return

            doc = SimpleDocTemplate(report_path, pagesize=letter)
            styles = getSampleStyleSheet()
            story = []

            # --- Cover Page ---
            story.append(Paragraph("STRUCTURAL CRACK ANALYSIS REPORT", styles['h1']))
            story.append(Spacer(1, 0.5*inch))
            story.append(Paragraph(f"<b>Date:</b> {datetime.date.today().strftime('%B %d, %Y')}", styles['Normal']))
            story.append(Paragraph(f"<b>Location:</b> {self.location_entry.get() or 'N/A'}", styles['Normal']))
            story.append(Paragraph(f"<b>Wall Type:</b> {self.wall_type_entry.get() or 'N/A'}", styles['Normal']))
            story.append(Paragraph(f"<b>Structure Age:</b> {self.structure_age_entry.get() or 'N/A'} years", styles['Normal']))
            story.append(Spacer(1, 2*inch))

            if self.processed_image is not None:
                # Create a copy for the report with markers
                report_image = self.processed_image.copy()
                for crack in self.crack_data:
                    try:
                        M = cv2.moments(crack['contour'])
                        if M["m00"] != 0:
                            cX = int(M["m10"] / M["m00"])
                            cY = int(M["m01"] / M["m00"])
                        else:
                            # Fallback for contours with zero area
                            x, y, _, _ = cv2.boundingRect(crack['contour'])
                            cX, cY = x, y

                        severity = crack.get("severity", "Moderate")
                        if severity == "Hairline":
                            color = (0, 255, 0)  # Green
                        elif severity == "Moderate":
                            color = (0, 165, 255)  # Orange
                        else:  # Severe
                            color = (0, 0, 255)  # Red
                        
                        print(f"Drawing circle for {crack['id']} at ({cX}, {cY})") # Debugging print
                        cv2.circle(report_image, (cX, cY), 10, color, -1) # Draw a filled circle
                        # Optionally, add text to the marker
                        cv2.putText(report_image, crack['id'].split()[-1], (cX - 5, cY + 5), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (255,255,255), 1)

                    except Exception as e:
                        print(f"Could not process crack for report marker: {e}")

                # Save a temporary image file for the report
                temp_img_path = "temp_report_image.jpg"
                cv2.imwrite(temp_img_path, report_image)
                
                # Add image to report, scaled to fit
                img_width, img_height = report_image.shape[1], report_image.shape[0]
                aspect = img_height / float(img_width)
                report_img_width = 6 * inch
                report_img = ReportLabImage(temp_img_path, width=report_img_width, height=report_img_width * aspect)
                story.append(report_img)
                story.append(Spacer(1, 0.2*inch))

            # --- Crack Summary Table ---
            story.append(Paragraph("Crack Summary", styles['h2']))
            table_data = [["ID", "Severity", "Area (mm²)", "Position (x,y)", "Dimensions (w,h, mm)"]]
            for crack in self.crack_data:
                table_data.append([crack["id"], crack["severity"], crack["area"], crack["position"], crack["dimensions"]])
            
            crack_table = Table(table_data)
            crack_table.setStyle(TableStyle([
                ('BACKGROUND', (0,0), (-1,0), colors.grey),
                ('TEXTCOLOR',(0,0),(-1,0),colors.whitesmoke),
                ('ALIGN', (0,0), (-1,-1), 'CENTER'),
                ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
                ('BOTTOMPADDING', (0,0), (-1,0), 12),
                ('BACKGROUND', (0,1), (-1,-1), colors.beige),
                ('GRID', (0,0), (-1,-1), 1, colors.black)
            ]))
            story.append(crack_table)
            story.append(Spacer(1, 0.5*inch))

            # --- Structural Analysis Summary ---
            story.append(Paragraph("STRUCTURAL ANALYSIS SUMMARY", styles['h2']))
            total_cracks = len(self.crack_data)
            severities = [c["severity"] for c in self.crack_data]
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
                conclusion_text = "<b>Conclusion:</b> The structure shows signs of developing issues. Monitoring and further investigation are recommended."
                recommendations = "1. Schedule a follow-up inspection within 6-12 months.\n2. Monitor the moderate cracks for any signs of growth.\n3. Consult a specialist if conditions worsen."


            else: # Only hairline or no cracks
                conclusion_text = "<b>Conclusion:</b> The structure appears to be in stable condition. The detected hairline cracks are minor and do not suggest immediate structural concern."
                recommendations = "1. Continue with regular visual inspections as per maintenance schedule.\n2. Document and monitor the hairline cracks for any changes in width or length over time.\n3. Ensure proper drainage and sealing to prevent water ingress, which could worsen cracks."

            story.append(Paragraph(conclusion_text, styles['Normal']))
            story.append(Spacer(1, 6*mm))
            story.append(Paragraph("<b>Recommendations:</b>", styles['h3']))
            story.append(Paragraph(recommendations.replace('\n', '<br/>'), styles['Normal']))

            # --- Build PDF ---
            doc.build(story)
            messagebox.showinfo("Success", f"Report successfully generated at {report_path}")

        except Exception as e:
            messagebox.showerror("Error", f"Failed to generate report: {str(e)}")
            traceback.print_exc()

            story.append(Spacer(1, 5*mm))
            story.append(Paragraph("<b>Recommendations:</b>", styles['Normal']))

            story.append(Paragraph(recommendations.replace('\n', '<br/>'), styles['Normal']))

            doc.build(story)
            os.remove(temp_img_path) # Clean up the temporary image file
            messagebox.showinfo("Success", f"Report successfully generated: {report_path}")

        except Exception as e:
            messagebox.showerror("Error", f"Failed to generate report: {e}")
            # Print traceback for debugging
            traceback.print_exc()



    def download_image(self):

        file_path = filedialog.asksaveasfilename(
            defaultextension=".png",
            filetypes=[("PNG files", "*.png"), ("JPG files", "*.jpg"), ("All files", "*.*")]
        )
        if file_path:
            try:
                cv2.imwrite(file_path, self.processed_image)
                messagebox.showinfo("Success", f"Image successfully downloaded to {file_path}")
            except Exception as e:
                messagebox.showerror("Error", f"Failed to download image: {str(e)}")

    def zoom_in(self):
        self.image_scale_factor *= 1.2
        self.display_image(self.active_image)

    def zoom_out(self):
        self.image_scale_factor /= 1.2
        self.display_image(self.active_image)

    def start_pan(self, event):
        self.pan_start_x = event.x
        self.pan_start_y = event.y

    def pan_image(self, event):
        dx = event.x - self.pan_start_x
        dy = event.y - self.pan_start_y
        self.canvas.move(tk.ALL, dx, dy)
        self.pan_start_x = event.x
        self.pan_start_y = event.y

    def end_pan(self, event):
        pass

    def toggle_manual_edit(self):
        self.is_manual_editing = not self.is_manual_editing
        if self.is_manual_editing:
            self.manual_edit_frame.pack(pady=10, padx=10, fill=tk.X)
            self.canvas.unbind("<ButtonPress-1>")
            self.canvas.unbind("<B1-Motion>")
            self.canvas.unbind("<ButtonRelease-1>")
            self.canvas.bind("<ButtonPress-1>", self.on_canvas_click)
        else:
            self.manual_edit_frame.pack_forget()
            self.deactivate_all_modes()

    def on_canvas_click(self, event):
        if self.is_drawing_mode:
            return # Let drawing handlers manage this

        if self.eraser_active:
            self.erase_crack(event)
            return

        if self.is_manual_editing:
            # Convert canvas coordinates to original image coordinates
            if not self.display_info or self.display_info.get("final_scale", 0) <= 0:
                return

            info = self.display_info
            start_x = info["canvas_x"] - info["final_w"] / 2
            start_y = info["canvas_y"] - info["final_h"] / 2
            
            orig_x = (event.x - start_x) / info["final_scale"]
            orig_y = (event.y - start_y) / info["final_scale"]

            # Find the selected crack
            self.selected_crack_index = None
            for i, crack in enumerate(self.crack_data):
                dist = cv2.pointPolygonTest(crack['contour'], (orig_x, orig_y), True)
                if dist >= 0:
                    self.selected_crack_index = i
                    break
            
            if self.selected_crack_index is not None:
                self.show_crack_details()

    def show_crack_details(self):
        if self.selected_crack_index is None:
            return

        crack = self.crack_data[self.selected_crack_index]
        
        details_win = tk.Toplevel(self)
        details_win.title("Crack Details")
        
        tk.Label(details_win, text=f"ID: {crack['id']}").pack(padx=10, pady=5)
        tk.Label(details_win, text=f"Severity:").pack(padx=10, pady=2)
        
        severity_var = tk.StringVar(value=crack['severity'])
        sev_menu = ttk.Combobox(details_win, textvariable=severity_var, values=["Hairline", "Moderate", "Severe"])
        sev_menu.pack(padx=10, pady=5)

        def save_changes():
            new_severity = severity_var.get()
            self.crack_data[self.selected_crack_index]['severity'] = new_severity
            self.redraw_cracks()
            details_win.destroy()

        tk.Button(details_win, text="Save", command=save_changes).pack(pady=10)

    def set_crack_severity(self, severity):
        self.current_severity = severity
        if self.selected_crack_index is not None:
            self.crack_data[self.selected_crack_index]['severity'] = severity
            self.redraw_cracks()

    def activate_drawing_mode(self):
        self.deactivate_all_modes()
        self.is_drawing_mode = True
        self.canvas.config(cursor="pencil")
        self.canvas.bind("<ButtonPress-1>", self.start_drawing)
        self.canvas.bind("<B1-Motion>", self.draw_line)
        self.canvas.bind("<ButtonRelease-1>", self.end_drawing)

    def start_drawing(self, event):
        self.current_drawing = [(event.x, event.y)]

    def draw_line(self, event):
        if self.current_drawing:
            x1, y1 = self.current_drawing[-1]
            self.canvas.create_line(x1, y1, event.x, event.y, fill="red", width=2)
            self.current_drawing.append((event.x, event.y))

    def end_drawing(self, event):
        if not self.current_drawing or not self.display_info:
            return

        # Convert canvas coordinates to original image coordinates
        info = self.display_info
        start_x = info["canvas_x"] - info["final_w"] / 2
        start_y = info["canvas_y"] - info["final_h"] / 2
        
        new_contour = []
        for p in self.current_drawing:
            orig_x = (p[0] - start_x) / info["final_scale"]
            orig_y = (p[1] - start_y) / info["final_scale"]
            new_contour.append([orig_x, orig_y])
        
        new_contour = np.array(new_contour, dtype=np.int32)
        area = cv2.contourArea(new_contour)
        perimeter = cv2.arcLength(new_contour, False)
        x, y, w, h = cv2.boundingRect(new_contour)

        self.crack_data.append({
            "id": f"Manual {len(self.crack_data) + 1}",
            "area": f"{area:.2f}",
            "perimeter": f"{perimeter:.2f}",
            "severity": self.current_severity,
            "position": f"{x}, {y}",
            "dimensions": f"{w}x{h}",
            "contour": new_contour
        })
        
        self.current_drawing = []
        self.redraw_cracks()
        self.deactivate_all_modes()

    def activate_eraser(self):
        self.deactivate_all_modes()
        self.eraser_active = True
        self.canvas.config(cursor="dotbox")
        self.canvas.bind("<B1-Motion>", self.erase_crack)

    def erase_crack(self, event):
        if not self.display_info: return

        info = self.display_info
        start_x = info["canvas_x"] - info["final_w"] / 2
        start_y = info["canvas_y"] - info["final_h"] / 2
        
        orig_x = (event.x - start_x) / info["final_scale"]
        orig_y = (event.y - start_y) / info["final_scale"]

        cracks_to_remove = []
        for i, crack in enumerate(self.crack_data):
            dist = cv2.pointPolygonTest(crack['contour'], (orig_x, orig_y), True)
            if abs(dist) < self.eraser_radius:
                cracks_to_remove.append(i)
        
        # Remove in reverse to avoid index shifting issues
        for i in sorted(cracks_to_remove, reverse=True):
            del self.crack_data[i]
        
        if cracks_to_remove:
            self.redraw_cracks()

    def redraw_cracks(self):
        if self.original_image is None: return
        self.processed_image = self.original_image.copy()

        for crack in self.crack_data:
            severity = crack.get("severity", "Moderate")
            if severity == "Hairline":
                color = (0, 255, 0)
            elif severity == "Moderate":
                color = (0, 165, 255)
            else: # Severe
                color = (0, 0, 255)
            
            # Use polylines for manually added cracks to avoid filled shapes
            if "Manual" in crack["id"]:
                cv2.polylines(self.processed_image, [crack['contour']], isClosed=False, color=color, thickness=2)
            else:
                cv2.drawContours(self.processed_image, [crack['contour']], -1, color, 2)

        self.active_image = self.processed_image
        self.display_image(self.active_image)

    def deactivate_all_modes(self):
        self.is_drawing_mode = False
        self.eraser_active = False
        self.canvas.config(cursor="")
        self.canvas.unbind("<ButtonPress-1>")
        self.canvas.unbind("<B1-Motion>")
        self.canvas.unbind("<ButtonRelease-1>")
        self.canvas.bind("<ButtonPress-1>", self.on_canvas_click)

if __name__ == "__main__":
    app = CrackAnalysisTool()
    app.mainloop()
