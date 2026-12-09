import { Component, EventEmitter, OnDestroy, OnInit, Output } from '@angular/core';
import { Subscription } from 'rxjs';
import { PaginationService, PaginatorConfig } from 'src/app/services/pagination.service';

// a page number, or null for an ellipsis gap
type PageSlot = number | null;

@Component({
  selector: 'app-pagination',
  templateUrl: './pagination.component.html',
  styleUrls: ['./pagination.component.scss']
})
export class PaginationComponent implements OnInit, OnDestroy {

  // set by the landing page through PaginationService.configurePaginator
  currentPage = 1;
  total = 0;
  limit = 20;

  pagesCount = 0;
  slots: PageSlot[] = [];

  @Output() changePage = new EventEmitter<number>();

  private sub?: Subscription;

  constructor(private pagService: PaginationService) {}

  ngOnInit(): void {
    this.sub = this.pagService.viewChanged.subscribe((config: PaginatorConfig) => {
      this.currentPage = config.currentPage;
      this.total = config.total;
      this.limit = config.limit;
      this.update();
    });
  }

  ngOnDestroy(): void {
    this.sub?.unsubscribe();
  }

  prevPage(): void {
    this.goTo(this.currentPage - 1);
  }

  nextPage(): void {
    this.goTo(this.currentPage + 1);
  }

  goTo(page: number): void {
    if (page < 1 || page > this.pagesCount || page === this.currentPage) return;
    this.currentPage = page;
    this.update();
    this.changePage.emit(page);
  }

  private update(): void {
    this.pagesCount = this.limit > 0 ? Math.ceil(this.total / this.limit) : 0;
    this.currentPage = Math.min(Math.max(this.currentPage, 1), Math.max(this.pagesCount, 1));
    this.slots = this.buildSlots(this.currentPage, this.pagesCount);
  }

  // always the first and last page and the current page's neighbours; a gap of one page shows that page instead of "…"
  private buildSlots(current: number, count: number): PageSlot[] {
    if (count <= 7) return Array.from({ length: count }, (_, i) => i + 1);

    const pages = new Set([1, count, current - 1, current, current + 1]);
    if (current <= 3) [2, 3, 4].forEach(p => pages.add(p));
    if (current >= count - 2) [count - 3, count - 2, count - 1].forEach(p => pages.add(p));

    const sorted = [...pages].filter(p => p >= 1 && p <= count).sort((a, b) => a - b);
    const slots: PageSlot[] = [];
    sorted.forEach((page, i) => {
      const previous = sorted[i - 1];
      if (previous !== undefined && page - previous === 2) slots.push(previous + 1);
      else if (previous !== undefined && page - previous > 2) slots.push(null);
      slots.push(page);
    });
    return slots;
  }
}
