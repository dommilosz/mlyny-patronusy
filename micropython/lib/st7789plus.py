from st7789py import ST7789,WHITE,BLACK
class ST7789p(ST7789):
    def text(self, s, x, y, color=WHITE, background=BLACK):
        """
        Wypisuje tekst przy użyciu wbudowanej czcionki MicroPython (8x8 pikseli).
        """
        import framebuf
        
        # Obliczamy wymiary obszaru tekstu (każdy znak to 8x8 pikseli)
        width = len(s) * 8
        height = 8
        
        # Tworzymy bufor (2 bajty na piksel dla formatu RGB565)
        buffer = bytearray(width * height * 2)
        
        # Tworzymy obiekt FrameBuffer powiązany z tym buforem
        # Używamy framebuf.RGB565 (skoro RGB565SW u Ciebie nie działa)
        fb = framebuf.FrameBuffer(buffer, width, height, framebuf.RGB565)
        
        # Rysujemy tekst w buforze
        fb.fill(background)
        fb.text(s, 0, 0, color)
        
        # Jeśli kolory będą odwrócone (np. zamiast białego niebieski), 
        # odkomentuj poniższe dwie linie (zamiana bajtów):
        # for i in range(0, len(buffer), 2):
        #     buffer[i], buffer[i+1] = buffer[i+1], buffer[i]
            
        # Wykorzystujemy Twoją funkcję blit_buffer do wysłania danych na ekran
        self.blit_buffer(buffer, x, y, width, height)